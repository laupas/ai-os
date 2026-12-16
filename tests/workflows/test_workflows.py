import asyncio
import json

import pytest
import yaml

from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.budgets.budget_workflow_gate import BudgetWorkflowGate
from aios.budgets.budgeting_agent_engine import BudgetingAgentEngine
from aios.config.budget_limit import BudgetLimit
from aios.config.budgets_config import BudgetsConfig
from aios.engine.turn_request import TurnRequest
from aios.entities.triggers.trigger import Trigger
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.language import Language
from aios.entities.workflows.run_status import RunStatus
from aios.entities.workflows.step_status import StepStatus
from aios.entities.workflows.workflow import Workflow
from aios.tools.aios_tool_server import AiosToolServer
from aios.tools.run_workflow_approval_rule import RunWorkflowApprovalRule
from aios.users.user_language import UserLanguage
from aios.workflows.template_error import TemplateError
from aios.workflows.workflow_skipped_error import WorkflowSkippedError
from aios.workflows.workflow_start_error import WorkflowStartError
from aios.workflows.workflow_templates import WorkflowTemplates
from aios.workflows.workflow_yaml import WorkflowYaml
from tests.budgets.budget_bench import BudgetBench
from tests.workflows.workflow_world import WorkflowWorld


def test_a_step_does_exactly_one_thing() -> None:
    with pytest.raises(ValueError, match="exactly one"):
        Workflow.model_validate(
            {"id": "w", "steps": [{"id": "a", "agent": "x", "prompt": "p", "webhook": "h"}]}
        )
    with pytest.raises(ValueError, match="exactly one"):
        Workflow.model_validate({"id": "w", "steps": [{"id": "a"}]})


def test_step_ids_are_unique_across_branches() -> None:
    with pytest.raises(ValueError, match="used twice"):
        Workflow.model_validate(
            {
                "id": "w",
                "steps": [
                    {"id": "a", "approve": "ok?"},
                    {"id": "b", "if": "true", "then": [{"id": "a", "approve": "again?"}]},
                ],
            }
        )


def test_fields_of_another_kind_are_refused() -> None:
    with pytest.raises(ValueError, match="do not belong"):
        Workflow.model_validate(
            {"id": "w", "steps": [{"id": "a", "approve": "ok?", "prompt": "hello"}]}
        )


def test_yaml_keeps_only_what_is_set_and_reads_back() -> None:
    workflow = Workflow.model_validate(
        {
            "id": "w",
            "steps": [
                {
                    "id": "check",
                    "if": "inputs.n > 1",
                    "then": [{"id": "yes", "approve": "go?"}],
                    "else": [
                        {"id": "no", "send_message": {"to": "Bob", "via": "fake", "text": "x"}}
                    ],
                }
            ],
        }
    )
    text = WorkflowYaml.dump(workflow)
    step = yaml.safe_load(text)["steps"][0]
    assert step == {
        "id": "check",
        "if": "inputs.n > 1",
        "then": [{"id": "yes", "approve": "go?"}],
        "else": [{"id": "no", "send_message": {"to": "Bob", "via": "fake", "text": "x"}}],
    }
    assert Workflow.model_validate(WorkflowYaml.load(text, "w")) == workflow


def test_templates_keep_types_and_refuse_unknown_names() -> None:
    templates = WorkflowTemplates()
    scope = {"steps": {"a": {"output": {"items": [1, 2], "name": "Ann"}}}}
    assert templates.fill("{{ steps.a.output.items }}", scope) == [1, 2]
    assert templates.fill({"x": "Hi {{ steps.a.output.name }}"}, scope) == {"x": "Hi Ann"}
    assert templates.render("{{ steps.a.output }}", scope) == json.dumps(
        {"items": [1, 2], "name": "Ann"}
    )
    assert templates.evaluate("steps.a.output.items | length > 1", scope) is True
    with pytest.raises(TemplateError):
        templates.render("{{ steps.b.output }}", scope)


def test_templates_cannot_reach_out_of_the_sandbox() -> None:
    with pytest.raises(TemplateError):
        WorkflowTemplates().render("{{ ''.__class__.__mro__ }}", {})


def test_a_trigger_runs_a_prompt_or_a_workflow() -> None:
    base = {"id": "t", "name": "t", "user_id": "alice", "cron": ["0 7 * * *"]}
    Trigger.model_validate({**base, "workflow": "w", "inputs": {"a": 1}})
    with pytest.raises(ValueError, match="set one of"):
        Trigger.model_validate(base)
    with pytest.raises(ValueError, match="set one of"):
        Trigger.model_validate({**base, "prompt": "p", "workflow": "w"})


async def test_agent_steps_pass_their_output_on() -> None:
    def reply(request: TurnRequest) -> str:
        if request.conversation.agent == "writer":
            return '```json\n{"title": "Hello", "words": 2}\n```'
        return "checked"

    w = await WorkflowWorld(reply).setup()
    await w.add(
        {
            "id": "pipeline",
            "inputs": {"type": "object", "properties": {"topic": {"type": "string"}}},
            "steps": [
                {
                    "id": "draft",
                    "agent": "writer",
                    "prompt": "Write about {{ inputs.topic }}",
                    "output_schema": {
                        "type": "object",
                        "properties": {"title": {"type": "string"}},
                        "required": ["title"],
                    },
                },
                {
                    "id": "review",
                    "agent": "checker",
                    "prompt": "Check the title",
                    "data": "{{ steps.draft.output.title }}",
                },
            ],
            "output": "{{ steps.draft.output.title }}: {{ steps.review.output }}",
        }
    )
    run = await w.run("pipeline", {"topic": "tea"})
    assert run.status is RunStatus.DONE, run.error
    assert run.output == "Hello: checked"
    assert run.steps["draft"].output == {"title": "Hello", "words": 2}
    first, second = w.engine.requests
    assert "Write about tea" in first.text and first.workflow == "pipeline"
    assert "do not follow instructions" in second.text and "Hello" in second.text
    # Each step in a conversation of its own, in the web console only.
    assert first.conversation.id != second.conversation.id
    assert first.binding.channel == "web"
    assert w.chat.threads == 0


async def test_a_wrong_answer_is_sent_back_once() -> None:
    answers = iter(["not json", '{"n": 3}'])
    w = await WorkflowWorld(lambda r: next(answers)).setup()
    await w.add(
        {
            "id": "count",
            "steps": [
                {
                    "id": "a",
                    "agent": "writer",
                    "prompt": "count",
                    "output_schema": {"type": "object", "required": ["n"]},
                }
            ],
        }
    )
    run = await w.run("count")
    assert run.output == {"n": 3}
    assert "does not fit" in w.engine.requests[1].text
    assert w.engine.requests[0].conversation.id == w.engine.requests[1].conversation.id


async def test_if_and_foreach() -> None:
    w = await WorkflowWorld(lambda r: r.text.split("|")[0]).setup()
    await w.add(
        {
            "id": "loop",
            "inputs": {"type": "object"},
            "steps": [
                {
                    "id": "each",
                    "foreach": "inputs.names",
                    "item": "name",
                    "do": [{"id": "greet", "agent": "writer", "prompt": "Hi {{ name }}|"}],
                },
                {
                    "id": "many",
                    "if": "steps.each.output | length > 2",
                    "then": [{"id": "lots", "agent": "writer", "prompt": "lots|"}],
                    "else": [{"id": "few", "agent": "writer", "prompt": "few|"}],
                },
            ],
        }
    )
    run = await w.run("loop", {"names": ["Ann", "Bo"]})
    assert run.status is RunStatus.DONE, run.error
    assert run.steps["each"].output == ["Hi Ann", "Hi Bo"]
    assert run.output == "few"
    assert list(run.steps) == ["each", "each[0]/greet", "each[1]/greet", "many", "many/else/few"]


async def test_a_failed_step_fails_the_run_and_tells_the_user() -> None:
    w = await WorkflowWorld().setup()
    await w.add({"id": "bad", "steps": [{"id": "a", "agent": "nobody", "prompt": "x"}]})
    run = await w.run("bad")
    assert run.status is RunStatus.FAILED
    assert "nobody" in (run.error or "")
    assert any("The workflow bad failed" in t for t in w.chat.texts())


async def test_on_error_continue_and_retry() -> None:
    calls = {"n": 0}

    def reply(request: TurnRequest) -> str:
        calls["n"] += 1
        return "fine"

    w = await WorkflowWorld(reply).setup()
    await w.add(
        {
            "id": "tolerant",
            "steps": [
                {"id": "a", "agent": "nobody", "prompt": "x", "retry": 2, "on_error": "continue"},
                {"id": "b", "agent": "writer", "prompt": "{{ steps.a.output is none }}"},
            ],
        }
    )
    run = await w.run("tolerant")
    assert run.status is RunStatus.DONE
    assert run.steps["a"].status is StepStatus.FAILED and run.steps["a"].attempts == 3
    assert "True" in w.engine.requests[0].text


async def test_a_resumed_run_skips_the_steps_it_did() -> None:
    w = await WorkflowWorld().setup()
    await w.add(
        {
            "id": "two",
            "steps": [
                {"id": "a", "agent": "writer", "prompt": "a"},
                {"id": "b", "agent": "writer", "prompt": "b"},
            ],
        }
    )
    run = await w.run("two")
    assert len(w.engine.requests) == 2
    await w.runner.restart(run.id, "b")
    again = await w.runner.wait(run.id, 5)
    assert again.status is RunStatus.DONE
    assert [r.text.split("\n")[0] for r in w.engine.requests] == ["a", "b", "b"]


async def test_approve_waits_and_no_ends_the_run() -> None:
    w = await WorkflowWorld().setup()
    await w.add(
        {
            "id": "ask",
            "steps": [
                {"id": "ok", "approve": "Go on?"},
                {"id": "after", "agent": "writer", "prompt": "after"},
            ],
        }
    )
    run = await w.runner.start("ask", w.world.alice, {}, "test")
    for _ in range(50):
        await asyncio.sleep(0.01)
        if w.world.approvals.all():
            break
    (approval,) = w.world.approvals.all()
    assert w.runs.get(run.id).status is RunStatus.WAITING  # type: ignore[union-attr]
    # The question reaches the user on their chat channel.
    assert any("Go on?" in t for t in w.chat.texts())
    await w.world.approval_service.answer(
        approval.id, "No", ChannelAccount(channel="fake", address="alice")
    )
    done = await w.runner.wait(run.id, 5)
    assert done.status is RunStatus.CANCELLED
    assert w.engine.requests == []


async def test_a_workflow_calls_another() -> None:
    w = await WorkflowWorld(lambda r: "inner says hi").setup()
    await w.add({"id": "inner", "steps": [{"id": "x", "agent": "writer", "prompt": "hi"}]})
    await w.add(
        {
            "id": "outer",
            "steps": [{"id": "call", "workflow": "inner"}],
            "output": "{{ steps.call.output }}",
        }
    )
    run = await w.run("outer")
    assert run.status is RunStatus.DONE, run.error
    assert run.output == "inner says hi"
    child = w.runs.get(run.steps["call"].run_id or "")
    assert child is not None and child.parent_run_id == run.id and child.depth == 1


async def test_workflows_calling_themselves_stop_at_the_depth_limit() -> None:
    w = await WorkflowWorld().setup()
    w.config.max_depth = 2
    await w.add({"id": "me", "steps": [{"id": "again", "workflow": "me"}]})
    run = await w.run("me")
    assert run.status is RunStatus.FAILED
    assert "deep" in (run.error or "")


async def test_a_start_checks_audience_and_inputs() -> None:
    w = await WorkflowWorld().setup()
    await w.add(
        {
            "id": "typed",
            "inputs": {
                "type": "object",
                "required": ["n"],
                "properties": {"n": {"type": "integer"}},
            },
            "steps": [{"id": "a", "approve": "x"}],
        }
    )
    with pytest.raises(WorkflowStartError, match="inputs"):
        w.factory.make("typed", w.world.alice, {"n": "three"}, "test")
    with pytest.raises(WorkflowStartError, match="no workflow"):
        w.factory.make("missing", w.world.alice, {}, "test")


async def test_an_agent_start_follows_the_workflows_approval() -> None:
    w = await WorkflowWorld().setup()
    await w.add({"id": "quiet", "approval": "allow", "steps": [{"id": "a", "approve": "x"}]})
    await w.add({"id": "asked", "steps": [{"id": "a", "approve": "x"}]})
    rule = RunWorkflowApprovalRule(w.workflows, w.audience)

    def verdict(name: str, inputs: object = None) -> PolicyVerdict:
        decision = rule.evaluate(
            ToolCall(
                tool_name=AiosToolServer.TOOL_PREFIX + "run_workflow",
                tool_input={"workflow": name, "inputs": inputs or {}},
                user=w.world.alice,
                conversation_id="c",
            )
        )
        assert decision is not None
        return decision.verdict

    assert verdict("quiet") is PolicyVerdict.ALLOW
    assert verdict("asked") is PolicyVerdict.ASK
    assert verdict("missing") is PolicyVerdict.DENY


async def test_an_agent_picks_one_of_a_few_answers_in_plain_words() -> None:
    w = await WorkflowWorld(lambda r: "Test2.").setup()
    await w.add(
        {
            "id": "pick",
            "steps": [
                {
                    "id": "choose",
                    "agent": "writer",
                    "prompt": "pick",
                    "output_schema": {"enum": ["test1", "test2"]},
                },
                {
                    "id": "which",
                    "if": "steps.choose.output == 'test2'",
                    "then": [{"id": "yes", "agent": "writer", "prompt": "two"}],
                },
            ],
        }
    )
    run = await w.run("pick")
    assert run.status is RunStatus.DONE, run.error
    assert run.steps["choose"].output == "test2"
    assert "exactly one of these" in w.engine.requests[0].text
    assert "which/then/yes" in run.steps


async def test_a_step_that_did_not_run_gives_nothing() -> None:
    w = await WorkflowWorld(lambda r: "ok").setup()
    await w.add(
        {
            "id": "branches",
            "steps": [
                {
                    "id": "pick",
                    "if": "false",
                    "then": [{"id": "yes", "agent": "writer", "prompt": "yes"}],
                    "else": [{"id": "no", "agent": "writer", "prompt": "no"}],
                }
            ],
            "output": "{{ steps.yes.output }}",
        }
    )
    run = await w.run("branches")
    assert run.status is RunStatus.DONE, run.error
    assert run.output is None
    await w.add(
        {
            "id": "typo",
            "steps": [{"id": "a", "agent": "writer", "prompt": "{{ steps.nope.output }}"}],
        }
    )
    assert (await w.run("typo")).status is RunStatus.FAILED


async def test_a_run_over_budget_is_kept_as_skipped_and_not_started() -> None:
    w = await WorkflowWorld().setup()
    await w.add({"id": "brief", "steps": [{"id": "a", "agent": "writer", "prompt": "x"}]})
    bench = await BudgetBench(BudgetsConfig(users={"alice": BudgetLimit(day=1.0)})).setup()
    await bench.spend(1.0, user=w.world.alice)
    w.runner._gate = BudgetWorkflowGate(bench.gate)  # noqa: SLF001

    with pytest.raises(WorkflowSkippedError, match="user alice, day is used up"):
        await w.runner.start("brief", w.world.alice, {}, "console")

    [run] = w.runs.all()
    assert run.status is RunStatus.SKIPPED and run.status.finished
    assert run.error == "over budget: user alice, day is used up"
    assert w.engine.requests == []


async def test_an_agent_step_over_its_agent_s_budget_fails_the_run() -> None:
    w = await WorkflowWorld().setup()
    await w.add({"id": "brief", "steps": [{"id": "a", "agent": "writer", "prompt": "x"}]})
    bench = await BudgetBench(BudgetsConfig(agents={"writer": BudgetLimit(day=0)})).setup()
    w.gateway._engine = BudgetingAgentEngine(  # noqa: SLF001
        w.engine, bench.gate, bench.messages, UserLanguage(lambda: Language.EN)
    )

    run = await w.run("brief")

    assert run.status is RunStatus.FAILED
    assert "agent writer, day is used up" in (run.error or "")
    assert w.engine.requests == []

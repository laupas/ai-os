from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.entities.agents.agent import Agent
from aios.entities.users.user import User
from aios.web.agent_edit_scope import AgentEditScope
from tests.agents.agent_world import AgentWorld

USER = User(id="u", name="Alice")
REMOTE = "mcp__aios__run_remote_agent"


def _call(caller: str, tool: str, **tool_input: object) -> ToolCall:
    return ToolCall(
        tool_name=tool, tool_input=tool_input, user=USER, conversation_id="c", agent=caller
    )


def _denied(w: AgentWorld, call: ToolCall) -> bool:
    decision = w.rule.evaluate(call)
    return decision is not None and decision.verdict is PolicyVerdict.DENY


async def _world(tmp_path) -> AgentWorld:  # type: ignore[no-untyped-def]
    w = AgentWorld(tmp_path)
    await w.agents.save(Agent(id="local", description="On the Mac.", prompt="p", runs_on=["mac"]))
    return w


async def test_an_agent_that_delegates_hands_work_to_agents_on_runners(tmp_path) -> None:
    w = await _world(tmp_path)
    assert not _denied(w, _call("orchestrator", REMOTE, agent="local", task="x"))
    assert _denied(w, _call("orchestrator", REMOTE, agent="calendar", task="x"))
    assert _denied(w, _call("messenger", REMOTE, agent="local", task="x"))


async def test_an_agent_on_a_runner_is_no_subagent(tmp_path) -> None:
    w = await _world(tmp_path)
    assert _denied(w, _call("orchestrator", "Task", subagent_type="local"))
    listing = w.agents.prompt_of(Agent(id="o", description="d", prompt="Agents:\n{{agents}}"))
    assert "`local`: On the Mac. (runs on a runner" in listing


async def test_only_an_administrator_decides_where_an_agent_runs(tmp_path) -> None:
    w = await _world(tmp_path)
    scope = AgentEditScope(w.agents, w.connectors, w.store, _NoAudience())  # type: ignore[arg-type]
    caller = _Caller()
    before = w.agents.get("calendar")
    assert before is not None
    moved = before.model_copy(update={"runs_on": ["mac"]})
    assert (
        scope.refusal(caller, before, moved) == "only an administrator decides where an agent runs"
    )  # type: ignore[arg-type]
    current = w.agents.get("local")
    assert current is not None
    opened = current.model_copy(update={"host_access": "full"})
    assert scope.refusal(caller, current, opened) is not None  # type: ignore[arg-type]


class _NoAudience:
    def includes(self, user: object, available_to: object) -> bool:
        return False


class _Caller:
    user = User(id="m", name="Manager")

    def can(self, permission: object) -> bool:
        return False

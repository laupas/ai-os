from collections.abc import Awaitable, Callable

from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.channels.channel_directory import ChannelDirectory
from aios.channels.owner_notice import OwnerNotice
from aios.channels.thread_starter import ThreadStarter
from aios.conversations.conversation_deleter import ConversationDeleter
from aios.conversations.conversation_delivery import ConversationDelivery
from aios.conversations.thread_opener import ThreadOpener
from aios.conversations.turn_canceller import TurnCanceller
from aios.engine.agent_engine import AgentEngine, ProgressCallback, TextCallback
from aios.engine.turn_request import TurnRequest
from aios.engine.turn_result import TurnResult
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.triggers.trigger import Trigger
from aios.entities.triggers.trigger_run import TriggerRun
from aios.entities.triggers.trigger_run_outcome import TriggerRunOutcome
from aios.entities.usage.token_counts import TokenCounts
from aios.entities.usage.turn_metrics import TurnMetrics
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.tools.nothing_to_report_tool import NothingToReportTool
from aios.tools.quiet_run_approval_rule import QuietRunApprovalRule
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError
from aios.triggers.quiet_trigger_run import QuietTriggerRun
from aios.triggers.quiet_verdicts import QuietVerdicts
from aios.triggers.trigger_run_log import TriggerRunLog
from aios.triggers.trigger_runner import TriggerRunner
from aios.workflows.run_places import RunPlaces
from tests.fakes.fake_channel import FakeChannel
from tests.fakes.world import World

Behaviour = Callable[[TurnRequest, NothingToReportTool], Awaitable[str]]


class _StartingChannel(FakeChannel, ThreadStarter):
    def __init__(self, name: str) -> None:
        super().__init__(name)
        self.opened: list[str] = []

    async def start_thread(self, address: str, text: str) -> ChannelBinding:
        self.opened.append(text)
        return ChannelBinding(channel=self.name, address=address, thread=f"t{len(self.opened)}")


class _Engine(AgentEngine):
    """Runs a scripted turn that may call `nothing_to_report` like the agent would."""

    def __init__(self) -> None:
        self.behaviour: Behaviour | None = None
        self.tool: NothingToReportTool | None = None
        self.seen_hidden: list[bool] = []
        self.world: World | None = None

    async def run_turn(
        self,
        request: TurnRequest,
        on_progress: ProgressCallback,
        on_text: TextCallback | None = None,
    ) -> TurnResult:
        assert self.behaviour is not None and self.tool is not None and self.world is not None
        stored = self.world.conversations.get(request.conversation.id)
        self.seen_hidden.append(bool(stored and stored.hidden))
        text = await self.behaviour(request, self.tool)
        metrics = TurnMetrics(tokens=TokenCounts(input=50, output=5), cost_usd=0.01)
        return TurnResult(text=text, metrics=metrics)


async def _say(request: TurnRequest, tool: NothingToReportTool, summary: str) -> None:
    context = ToolContext(
        conversation_id=request.conversation.id, user=request.user, binding=request.binding
    )
    await tool.run({"summary": summary}, context)


async def _all_clear(request: TurnRequest, tool: NothingToReportTool) -> str:
    await _say(request, tool, "No conflicts tomorrow, no urgent mail.")
    return "All clear."


async def _conflict(request: TurnRequest, tool: NothingToReportTool) -> str:
    return "Tomorrow 10:00 and 10:30 overlap."


async def _fails(request: TurnRequest, tool: NothingToReportTool) -> str:
    raise TimeoutError("the agent worked for more than 5 minutes")


async def _clear_then_fails(request: TurnRequest, tool: NothingToReportTool) -> str:
    await _say(request, tool, "fine")
    raise TimeoutError("the agent worked for more than 5 minutes")


class _Quiet:
    def __init__(self) -> None:
        self.engine = _Engine()
        self.world = World(self.engine)
        self.engine.world = self.world
        self.web, self.chat = _StartingChannel("web"), _StartingChannel("fake")
        self.verdicts = QuietVerdicts()
        self.engine.tool = NothingToReportTool(self.verdicts)

    async def setup(self) -> "_Quiet":
        w = self.world
        await w.setup()
        w.channels = ChannelDirectory(
            {"web": lambda: self.web, "fake": lambda: self.chat}, ["web", "fake"]
        )
        w.gateway._channels = w.channels
        w.gateway._delivery = ConversationDelivery(w.channels)
        runs: Collection[TriggerRun] = Collection(
            CollectionDefinition(name="trigger-runs", entity=TriggerRun), w.store
        )
        self.log = TriggerRunLog(runs, w.clock, w.ids)
        quiet = QuietTriggerRun(
            w.conversations,
            RunPlaces(w.channels),
            ThreadOpener(w.channels),
            w.resolver,
            w.gateway,
            ConversationDeleter(w.conversations, w.recorder, TurnCanceller()),
            ConversationDelivery(w.channels),
            self.verdicts,
            OwnerNotice(w.users, w.channels),
        )
        self.runner = TriggerRunner(
            w.users, ThreadOpener(w.channels), w.gateway, runs=self.log, quiet=quiet
        )
        return self

    async def run(self, behaviour: Behaviour, **overrides: object) -> TriggerRun:
        self.engine.behaviour = behaviour
        data: dict[str, object] = {
            "id": "check",
            "prompt": "- calendar conflicts tomorrow\n- urgent unread mail",
            "cron": ["0 * * * *"],
            "user_id": "alice",
            "quiet": True,
        }
        trigger = Trigger.model_validate({**data, **overrides})
        await self.runner.run(trigger)
        return self.log.of(trigger.id)[0]


async def test_nothing_to_report_leaves_only_the_record() -> None:
    q = await _Quiet().setup()

    run = await q.run(_all_clear)

    assert run.outcome is TriggerRunOutcome.QUIET
    assert run.summary == "No conflicts tomorrow, no urgent mail."
    assert run.tokens.total == 55 and run.cost_usd == 0.01
    assert run.conversation_id is None
    assert q.world.conversations.all() == []  # nothing piles up
    assert q.chat.opened == [] and q.chat.texts() == []  # nothing was sent
    assert q.engine.seen_hidden == [True]  # hidden while the agent worked


async def test_a_run_that_does_not_say_so_reports_like_any_trigger() -> None:
    q = await _Quiet().setup()

    run = await q.run(_conflict)

    assert run.outcome is TriggerRunOutcome.REPORTED
    conversation = q.world.conversations.get(run.conversation_id or "")
    assert conversation is not None and not conversation.hidden
    assert conversation.trigger_id == "check"
    assert {b.channel for b in conversation.bindings} == {"web", "fake"}
    assert q.chat.texts() == ["Tomorrow 10:00 and 10:30 overlap."]  # once, where the user is
    assert q.web.texts() == ["Tomorrow 10:00 and 10:30 overlap."]  # the console had it already


async def test_a_failure_is_never_quiet_and_the_owners_hear_of_it() -> None:
    q = await _Quiet().setup()
    bob = q.world.users.get("bob")
    assert bob is not None
    await q.world.users.put(bob.model_copy(update={"group_ids": ["member"]}))  # chats, no owner

    run = await q.run(_fails, user_id="bob")

    assert run.outcome is TriggerRunOutcome.FAILED
    assert "worked for more than 5 minutes" in (run.error or "")
    conversation = q.world.conversations.get(run.conversation_id or "")
    assert conversation is not None and not conversation.hidden
    assert any("Something went wrong" in t for t in q.chat.texts())
    assert any("check of Bob failed" in t for t in q.chat.opened)  # to Alice, the owner


async def test_an_owner_s_own_failing_trigger_tells_them_once() -> None:
    q = await _Quiet().setup()

    run = await q.run(_fails)

    assert run.outcome is TriggerRunOutcome.FAILED
    assert not any("failed:" in t for t in q.chat.opened)  # no second notice


async def test_saying_all_is_well_then_failing_is_a_failure() -> None:
    q = await _Quiet().setup()

    run = await q.run(_clear_then_fails)

    assert run.outcome is TriggerRunOutcome.FAILED
    assert q.world.conversations.get(run.conversation_id or "") is not None
    assert not q.verdicts.expects(run.conversation_id or "")


async def test_a_hidden_run_left_by_a_restart_is_swept_and_the_rest_is_not_touched() -> None:
    q = await _Quiet().setup()
    reported = await q.run(_conflict)
    left = await q.world.resolver.resolve(
        ChannelBinding(channel="web", address="x", thread="left"), q.world.alice
    )
    await q.world.resolver.update(left.id, hidden=True, trigger_id="check")

    await q.run(_all_clear)

    assert q.world.conversations.get(left.id) is None
    assert q.world.conversations.get(reported.conversation_id or "") is not None


async def test_the_tool_is_refused_outside_a_quiet_run() -> None:
    tool = NothingToReportTool(QuietVerdicts())
    world = await World().setup()
    context = ToolContext(
        conversation_id="c",
        user=world.alice,
        binding=ChannelBinding(channel="fake", address="a", thread="t"),
    )
    try:
        await tool.run({"summary": "fine"}, context)
    except ToolError as exc:
        assert "not a trigger run that may stay quiet" in str(exc)
    else:
        raise AssertionError("a call outside a quiet run must be refused")


async def test_nobody_is_asked_from_a_hidden_run() -> None:
    world = await World().setup()
    hidden = await world.resolver.resolve(
        ChannelBinding(channel="web", address="a", thread="h"), world.alice
    )
    await world.resolver.update(hidden.id, hidden=True)
    rule = QuietRunApprovalRule(world.conversations)

    def call(tool: str, conversation_id: str) -> ToolCall:
        return ToolCall(
            tool_name=tool, tool_input={}, user=world.alice, conversation_id=conversation_id
        )

    refused = rule.evaluate(call("mcp__aios__ask_human", hidden.id))
    assert refused is not None and refused.verdict is PolicyVerdict.DENY
    assert rule.evaluate(call("mcp__aios__send_message", hidden.id)) is None
    assert rule.evaluate(call("mcp__aios__ask_human", "elsewhere")) is None


def test_a_quiet_trigger_runs_a_prompt_never_a_workflow() -> None:
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match="cannot be quiet"):
        Trigger.model_validate(
            {"id": "q", "workflow": "greet", "cron": ["0 7 * * *"], "user_id": "a", "quiet": True}
        )

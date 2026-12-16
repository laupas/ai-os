from datetime import UTC, date, datetime

import pytest
from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock, ToolUseBlock

from aios.engine.turn_failed_error import TurnFailedError
from aios.engine.turn_request import TurnRequest
from aios.engine.turn_result import TurnResult
from aios.engine.usage_meter import UsageMeter
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.memories.memory import Memory
from aios.entities.triggers.trigger import Trigger
from aios.entities.usage.token_counts import TokenCounts
from aios.entities.usage.turn_metrics import TurnMetrics
from aios.entities.usage.turn_outcome import TurnOutcome
from aios.entities.usage.turn_usage import TurnUsage
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_append_log import InMemoryAppendLog
from aios.usage.metered_agent_engine import MeteredAgentEngine
from aios.usage.service_charges import ServiceCharges
from aios.usage.usage_log import UsageLog
from aios.usage.usage_statistics import UsageStatistics
from tests.fakes.fake_engine import FakeEngine
from tests.fakes.world import World

USAGE = {"input_tokens": 10, "output_tokens": 5, "cache_read_input_tokens": 100}


def _result(cost: float = 0.25) -> ResultMessage:
    return ResultMessage(
        subtype="success",
        duration_ms=1200,
        duration_api_ms=900,
        is_error=False,
        num_turns=3,
        session_id="s",
        total_cost_usd=cost,
        model_usage={
            "claude-opus-5-5": {
                "inputTokens": 30,
                "outputTokens": 15,
                "cacheReadInputTokens": 300,
                "cacheCreationInputTokens": 7,
                "webSearchRequests": 0,
                "costUSD": cost,
                "contextWindow": 0,
                "maxOutputTokens": 0,
            }
        },
    )


def test_the_meter_splits_tokens_per_agent_and_counts_tools() -> None:
    meter = UsageMeter("orchestrator")
    delegate = ToolUseBlock(id="t1", name="Agent", input={"subagent_type": "calendar"})
    meter.observe(AssistantMessage(content=[delegate], model="m", usage=USAGE, message_id="a"))
    # The same API response again, with another block: counted once.
    meter.observe(
        AssistantMessage(content=[TextBlock(text="x")], model="m", usage=USAGE, message_id="a")
    )
    tool = ToolUseBlock(id="t2", name="mcp__google-calendar__list_events", input={})
    meter.observe(
        AssistantMessage(
            content=[tool], model="m", usage=USAGE, message_id="b", parent_tool_use_id="t1"
        )
    )
    metrics = meter.metrics(_result())
    assert metrics.agents == {
        "orchestrator": TokenCounts(input=10, output=5, cache_read=100),
        "calendar": TokenCounts(input=10, output=5, cache_read=100),
    }
    assert metrics.tools == {"Agent": 1, "mcp__google-calendar__list_events": 1}
    assert metrics.tokens == TokenCounts(input=30, output=15, cache_read=300, cache_write=7)
    assert metrics.cost_usd == 0.25
    assert metrics.models == {"claude-opus-5-5": 0.25}
    assert (metrics.duration_ms, metrics.num_turns) == (1200, 3)


async def _turn(world: World, engine: MeteredAgentEngine, trigger_id: str | None = None):  # type: ignore[no-untyped-def]
    binding = ChannelBinding(channel="fake", address="alice", thread="t")
    conversation = await world.resolver.resolve(binding, world.alice)

    async def progress(_):  # type: ignore[no-untyped-def]
        return None

    request = TurnRequest(
        conversation=conversation,
        user=world.alice,
        binding=binding,
        text="hi",
        trigger_id=trigger_id,
    )
    return await engine.run_turn(request, progress)


class MetricsEngine(FakeEngine):
    def __init__(self, metrics: TurnMetrics | None = None, error: Exception | None = None):
        super().__init__()
        self._metrics = metrics
        self._error = error

    async def run_turn(self, request, on_progress, on_text=None) -> TurnResult:  # type: ignore[no-untyped-def]
        if self._error is not None:
            raise self._error
        return TurnResult(text="ok", metrics=self._metrics)


async def test_every_turn_is_recorded_with_its_outcome() -> None:
    world = await World().setup()
    usage = UsageLog(InMemoryAppendLog())
    metrics = TurnMetrics(cost_usd=0.1, tokens=TokenCounts(input=5))
    await _turn(world, MeteredAgentEngine(MetricsEngine(metrics), usage, world.clock), "trig")
    failing = MetricsEngine(error=TurnFailedError("overloaded", metrics))
    with pytest.raises(TurnFailedError):
        await _turn(world, MeteredAgentEngine(failing, usage, world.clock))
    with pytest.raises(TimeoutError):
        await _turn(
            world, MeteredAgentEngine(MetricsEngine(error=TimeoutError()), usage, world.clock)
        )

    turns = await usage.read(date(2026, 10, 1), date(2026, 10, 31))
    assert [(t.outcome, t.trigger_id, t.agent) for t in turns] == [
        (TurnOutcome.OK, "trig", "orchestrator"),
        (TurnOutcome.ERROR, None, "orchestrator"),
        (TurnOutcome.TIMEOUT, None, "orchestrator"),
    ]
    assert turns[0].metrics == metrics and turns[1].metrics == metrics
    assert turns[2].metrics is None
    assert all(t.user_id == "alice" and t.channel == "fake" for t in turns)


async def test_a_trigger_run_carries_its_trigger_id() -> None:
    engine = FakeEngine()
    world = await World(engine=engine).setup()
    binding = ChannelBinding(channel="fake", address="alice", thread="run")
    await world.gateway.start_turn(world.alice, [binding], "check", trigger_id="t-1")
    assert engine.requests[0].trigger_id == "t-1"


def _usage(day: int, user: str, cost: float, month: int = 11, **extra) -> TurnUsage:  # type: ignore[no-untyped-def]
    return TurnUsage(
        at=datetime(2026, month, day, 12, tzinfo=UTC),
        user_id=user,
        conversation_id="c",
        channel=extra.pop("channel", "slack"),
        agent=extra.pop("agent", "orchestrator"),
        metrics=TurnMetrics(
            cost_usd=cost,
            tokens=TokenCounts(input=100),
            tools={"mcp__outlook__send": 2, "WebSearch": 1, "Agent": 1},
            agents={"orchestrator": TokenCounts(input=60), "outlook": TokenCounts(input=40)},
            models={"claude-opus-5-5": cost},
        ),
        **extra,
    )


async def test_months_are_read_and_deleted_whole() -> None:
    usage = UsageLog(InMemoryAppendLog())
    for month in (9, 10, 11):
        await usage.record(_usage(1, "alice", 1.0, month))
    assert len(await usage.read(date(2026, 10, 15), date(2026, 11, 2))) == 2
    await usage.delete_before(date(2026, 11, 20))
    left = await usage.read(date(2026, 1, 1), date(2026, 12, 31))
    assert [t.at.month for t in left] == [11]


async def test_the_report_adds_up_per_user_day_agent_connector_and_trigger() -> None:
    world = await World().setup()
    triggers: Collection[Trigger] = Collection(
        CollectionDefinition(name="triggers", entity=Trigger), world.store
    )
    memories: Collection[Memory] = Collection(
        CollectionDefinition(name="memories", entity=Memory), world.store
    )
    await triggers.put(
        Trigger(id="morning", aliases=["t1"], prompt="p", cron=["0 7 * * *"], user_id="bob")
    )
    await memories.put(Memory(id="m1", text="x", user_id="bob", created_at=world.clock.now()))
    now = datetime(2026, 11, 2, tzinfo=UTC)
    await world.conversations.put(
        Conversation(id="c1", participants=["bob"], created_at=now, updated_at=now)
    )
    usage = UsageLog(InMemoryAppendLog())
    await usage.record(_usage(2, "alice", 1.0))
    await usage.record(_usage(2, "bob", 0.5, trigger_id="t1", channel="web"))
    await usage.record(_usage(3, "bob", 0.25))
    await usage.record(_usage(9, "bob", 9.0))  # outside the period
    statistics = UsageStatistics(
        usage, world.users, world.conversations, triggers, memories, lambda: "Europe/Zurich"
    )

    report = await statistics.report(date(2026, 11, 1), date(2026, 11, 3))
    assert report.totals.cost_usd == 1.75 and report.totals.turns == 3
    assert [u.user_id for u in report.users] == ["alice", "bob"]
    bob = report.users[1]
    assert (bob.totals.turns, bob.triggered.turns, bob.triggered.cost_usd) == (2, 1, 0.5)
    assert bob.channels == {"web": 1, "slack": 1}
    assert bob.agents == {"orchestrator": 120, "outlook": 80}
    assert bob.connectors == {"outlook": 4, "WebSearch": 2}
    assert (bob.conversations_new, bob.triggers, bob.triggers_enabled, bob.memories) == (1, 1, 1, 1)
    assert [d.cost_usd for d in report.days] == [{}, {"alice": 1.0, "bob": 0.5}, {"bob": 0.25}]
    assert [(t.name, t.totals.turns) for t in report.triggers] == [("morning", 1)]

    only_bob = await statistics.report(date(2026, 11, 1), date(2026, 11, 3), {"bob"})
    assert [u.user_id for u in only_bob.users] == ["bob"]
    assert only_bob.totals.turns == 2


async def test_a_turn_just_after_local_midnight_counts_in_its_local_month() -> None:
    world = await World().setup()
    triggers: Collection[Trigger] = Collection(
        CollectionDefinition(name="triggers", entity=Trigger), world.store
    )
    memories: Collection[Memory] = Collection(
        CollectionDefinition(name="memories", entity=Memory), world.store
    )
    usage = UsageLog(InMemoryAppendLog())
    # 23:30 UTC on 30 November is 00:30 on 1 December in Zurich.
    late = _usage(30, "alice", 1.0).model_copy(
        update={"at": datetime(2026, 11, 30, 23, 30, tzinfo=UTC)}
    )
    await usage.record(late)
    statistics = UsageStatistics(
        usage, world.users, world.conversations, triggers, memories, lambda: "Europe/Zurich"
    )
    december = await statistics.report(date(2026, 12, 1), date(2026, 12, 31))
    november = await statistics.report(date(2026, 11, 1), date(2026, 11, 30))
    assert (december.totals.turns, november.totals.turns) == (1, 0)


async def test_service_charges_and_the_estimate_are_in_the_record_and_the_result() -> None:
    world = await World().setup()
    usage = UsageLog(InMemoryAppendLog())
    charges = ServiceCharges()
    engine = MeteredAgentEngine(
        MetricsEngine(TurnMetrics(cost_usd=0.1)), usage, world.clock, charges, lambda: True
    )
    binding = ChannelBinding(channel="fake", address="alice", thread="t")
    conversation = await world.resolver.resolve(binding, world.alice)
    charges.add(conversation.id, "images", 0.042)
    charges.add(conversation.id, "images", 0.042)
    charges.add("another", "images", 1.0)

    result = await _turn(world, engine)

    assert result.metrics is not None and result.metrics.services == {"images": 0.084}
    [turn] = await usage.read(date(2026, 10, 1), date(2026, 10, 31))
    assert turn.estimated and turn.group_ids == list(world.alice.group_ids)
    assert round(turn.total_usd, 6) == 0.184
    assert charges.take("another") == {"images": 1.0}


def test_a_record_from_before_budgets_still_reads() -> None:
    old = {
        "at": "2026-10-07T12:00:00Z",
        "user_id": "alice",
        "conversation_id": "c",
        "channel": "web",
        "agent": "orchestrator",
        "metrics": {"cost_usd": 0.5},
    }
    turn = TurnUsage.model_validate(old)
    assert (turn.estimated, turn.group_ids, turn.total_usd) == (False, [], 0.5)


async def test_the_report_counts_services_in_the_cost_and_says_when_it_is_estimated() -> None:
    world = await World().setup()
    usage = UsageLog(InMemoryAppendLog())
    at = datetime(2026, 10, 7, 12, 0, tzinfo=UTC)
    await usage.record(
        TurnUsage(
            at=at,
            user_id="alice",
            conversation_id="c",
            channel="web",
            agent="orchestrator",
            metrics=TurnMetrics(cost_usd=0.5, services={"images": 0.25}),
            estimated=True,
        )
    )
    triggers: Collection[Trigger] = Collection(
        CollectionDefinition(name="triggers", entity=Trigger), world.store
    )
    memories: Collection[Memory] = Collection(
        CollectionDefinition(name="memories", entity=Memory), world.store
    )
    statistics = UsageStatistics(
        usage, world.users, world.conversations, triggers, memories, lambda: "UTC"
    )
    report = await statistics.report(date(2026, 10, 1), date(2026, 10, 31))
    assert report.totals.cost_usd == 0.75
    assert report.services == {"images": 0.25}
    assert report.estimated


async def test_memory_consolidation_counts_per_user_under_its_own_name() -> None:
    world = await World().setup()
    triggers: Collection[Trigger] = Collection(
        CollectionDefinition(name="triggers", entity=Trigger), world.store
    )
    memories: Collection[Memory] = Collection(
        CollectionDefinition(name="memories", entity=Memory), world.store
    )
    usage = UsageLog(InMemoryAppendLog())
    await usage.record(
        _usage(2, "alice", 0.5, trigger_id="aios:memory-consolidation", agent="memory")
    )
    await usage.record(
        _usage(2, "bob", 0.25, trigger_id="aios:memory-consolidation", agent="memory")
    )
    await usage.record(
        _usage(3, "bob", 0.25, trigger_id="aios:memory-consolidation", agent="memory")
    )
    statistics = UsageStatistics(
        usage, world.users, world.conversations, triggers, memories, lambda: "Europe/Zurich"
    )

    report = await statistics.report(date(2026, 11, 1), date(2026, 11, 3))

    rows = {(t.name, t.user_id): (t.totals.turns, t.totals.cost_usd) for t in report.triggers}
    assert rows == {
        ("aios:memory-consolidation", "alice"): (1, 0.5),
        ("aios:memory-consolidation", "bob"): (2, 0.5),
    }

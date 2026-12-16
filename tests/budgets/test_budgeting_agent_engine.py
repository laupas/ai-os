import pytest

from aios.budgets.budget_exceeded_error import BudgetExceededError
from aios.budgets.budgeting_agent_engine import BudgetingAgentEngine
from aios.config.budget_limit import BudgetLimit
from aios.config.budgets_config import BudgetsConfig
from aios.engine.turn_request import TurnRequest
from aios.entities.budgets.budget_scope import BudgetScope
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.language import Language
from aios.usage.metered_agent_engine import MeteredAgentEngine
from aios.users.user_language import UserLanguage
from tests.budgets.budget_bench import BudgetBench
from tests.fakes.fake_engine import FakeEngine
from tests.fakes.world import World


async def _request(world: World, bench: BudgetBench, agent: str | None = None) -> TurnRequest:
    binding = ChannelBinding(channel="fake", address="pascal", thread="t")
    conversation = await world.resolver.resolve(binding, bench.pascal)
    if agent:
        conversation = conversation.model_copy(update={"agent": agent})
    return TurnRequest(conversation=conversation, user=bench.pascal, binding=binding, text="hi")


async def _progress(_):  # type: ignore[no-untyped-def]
    return None


def _engine(bench: BudgetBench, inner: FakeEngine, language: Language = Language.EN):
    metered = MeteredAgentEngine(inner, bench.sink, bench.clock)
    return BudgetingAgentEngine(metered, bench.gate, bench.messages, UserLanguage(lambda: language))


async def test_a_refused_turn_never_reaches_claude_and_is_no_turn_in_the_usage() -> None:
    world = await World().setup()
    bench = await BudgetBench(BudgetsConfig(users={"pascal": BudgetLimit(day=1.0)})).setup()
    await bench.spend(1.2)
    inner = FakeEngine()
    with pytest.raises(BudgetExceededError) as refused:
        await _engine(bench, inner).run_turn(await _request(world, bench), _progress)
    assert inner.requests == []
    assert len(await bench.log.read(bench.calendar.today(), bench.calendar.today())) == 1
    assert "user pascal, day" in refused.value.reply
    assert "1.20 of 1.00 USD" in refused.value.reply


async def test_the_refusal_is_in_the_users_language() -> None:
    world = await World().setup()
    bench = await BudgetBench(BudgetsConfig(users={"pascal": BudgetLimit(day=0)})).setup()
    with pytest.raises(BudgetExceededError) as refused:
        await _engine(bench, FakeEngine(), Language.DE).run_turn(
            await _request(world, bench), _progress
        )
    assert refused.value.reply.startswith("Nicht gestartet")


async def test_an_admitted_turn_holds_its_estimate_until_it_ends() -> None:
    world = await World().setup()
    bench = await BudgetBench(BudgetsConfig(users={"pascal": BudgetLimit(day=5.0)})).setup()
    held: list[float] = []

    async def look(_request):  # type: ignore[no-untyped-def]
        held.append(bench.ledger.reserved(BudgetScope.USER, "pascal"))

    await _engine(bench, FakeEngine(behaviour=look)).run_turn(
        await _request(world, bench), _progress
    )
    assert held == [0.05]
    assert bench.ledger.reserved(BudgetScope.USER, "pascal") == 0.0


async def test_a_failing_turn_gives_its_reservation_back() -> None:
    world = await World().setup()
    bench = await BudgetBench(BudgetsConfig(users={"pascal": BudgetLimit(day=5.0)})).setup()

    async def fail(_request):  # type: ignore[no-untyped-def]
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        await _engine(bench, FakeEngine(behaviour=fail)).run_turn(
            await _request(world, bench), _progress
        )
    assert bench.ledger.reserved(BudgetScope.USER, "pascal") == 0.0


async def test_the_agent_of_the_conversation_is_the_one_held_to_its_budget() -> None:
    world = await World().setup()
    bench = await BudgetBench(BudgetsConfig(agents={"research": BudgetLimit(day=0)})).setup()
    inner = FakeEngine()
    await _engine(bench, inner).run_turn(await _request(world, bench), _progress)
    with pytest.raises(BudgetExceededError):
        await _engine(bench, inner).run_turn(await _request(world, bench, "research"), _progress)
    assert len(inner.requests) == 1

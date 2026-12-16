import asyncio
from datetime import timedelta

from aios.config.budget_limit import BudgetLimit
from aios.config.budgets_config import BudgetsConfig
from aios.config.group_budget_limit import GroupBudgetLimit
from aios.entities.budgets.budget_period import BudgetPeriod
from aios.entities.budgets.budget_scope import BudgetScope
from tests.budgets.budget_bench import BudgetBench


async def test_a_turn_passes_until_the_budget_is_spent() -> None:
    bench = await BudgetBench(BudgetsConfig(users={"pascal": BudgetLimit(day=1.0)})).setup()
    first = await bench.gate.admit(bench.pascal, "orchestrator")
    assert first.refused is None
    bench.gate.release(first)
    await bench.spend(1.0)
    refused = await bench.gate.admit(bench.pascal, "orchestrator")
    assert refused.reservation is None
    assert refused.refused is not None
    assert refused.refused.label() == "user pascal, day"


async def test_the_strictest_of_several_budgets_decides() -> None:
    bench = await BudgetBench(
        BudgetsConfig(
            users={"pascal": BudgetLimit(day=10.0, month=100.0)},
            groups={"family": GroupBudgetLimit(month=50.0)},
            agents={"research": BudgetLimit(day=3.0)},
            triggers={"morning": BudgetLimit(month=2.0)},
        )
    ).setup()
    await bench.spend(2.5, agent="research", trigger_id="morning")
    # Only the trigger's budget (2 a month) is used up.
    refused = (await bench.gate.admit(bench.pascal, "research", "morning")).refused
    assert refused is not None
    assert (refused.scope, refused.target, refused.period) == (
        BudgetScope.TRIGGER,
        "morning",
        BudgetPeriod.MONTH,
    )
    # Without the trigger the agent's 3 a day still leaves room...
    admitted = await bench.gate.admit(bench.pascal, "research")
    assert admitted.refused is None
    bench.gate.release(admitted)
    # ...until it is used up too, and then it is the one named.
    await bench.spend(0.6, agent="research")
    refused = (await bench.gate.admit(bench.pascal, "research")).refused
    assert refused is not None and refused.target == "research"
    # The orchestrator is held only to the user's and the group's, both with room.
    assert (await bench.gate.admit(bench.pascal, "orchestrator")).refused is None


async def test_a_shared_group_budget_counts_every_member() -> None:
    bench = await BudgetBench(BudgetsConfig(groups={"family": GroupBudgetLimit(day=1.0)})).setup()
    await bench.spend(1.0, user=bench.anna)
    refused = (await bench.gate.admit(bench.pascal, "orchestrator")).refused
    assert refused is not None and refused.scope is BudgetScope.GROUP


async def test_a_per_member_group_budget_is_each_members_own() -> None:
    bench = await BudgetBench(
        BudgetsConfig(groups={"family": GroupBudgetLimit(day=1.0, per_member=True)})
    ).setup()
    await bench.spend(1.0, user=bench.anna)
    assert (await bench.gate.admit(bench.pascal, "orchestrator")).refused is None
    refused = (await bench.gate.admit(bench.anna, "orchestrator")).refused
    assert refused is not None and refused.user_id == "anna"
    assert refused.label() == "group family (per member, anna), day"


async def test_an_extension_lifts_a_budget_for_its_period_only() -> None:
    bench = await BudgetBench(BudgetsConfig(users={"pascal": BudgetLimit(day=1.0)})).setup()
    await bench.spend(1.0)
    await bench.extensions.grant(
        BudgetScope.USER, "pascal", BudgetPeriod.DAY, 0.5, "deadline", "alice"
    )
    admitted = await bench.gate.admit(bench.pascal, "orchestrator")
    assert admitted.refused is None
    bench.gate.release(admitted)
    bench.clock.advance(timedelta(days=1))
    await bench.spend(1.0)
    assert (await bench.gate.admit(bench.pascal, "orchestrator")).refused is not None


async def test_a_zero_budget_allows_nothing() -> None:
    bench = await BudgetBench(BudgetsConfig(agents={"costly": BudgetLimit(month=0)})).setup()
    assert (await bench.gate.admit(bench.pascal, "costly")).refused is not None


async def test_turns_started_together_near_the_limit_get_in_only_as_far_as_it_goes() -> None:
    bench = await BudgetBench(
        BudgetsConfig(users={"pascal": BudgetLimit(day=1.0)}, reserve_usd=0.1)
    ).setup()
    # 0.2 left: room for two turns' estimates of 0.1. Written to the log alone, so
    # the estimate is not the 0.8 of this one turn.
    await bench.log.record(bench.turn(0.8))
    started = asyncio.Event()

    async def turn() -> bool:
        admission = await bench.gate.admit(bench.pascal, "orchestrator")
        if admission.refused is not None:
            return False
        try:
            await started.wait()
            await bench.spend(0.1)
        finally:
            bench.gate.release(admission)
        return True

    tasks = [asyncio.create_task(turn()) for _ in range(3)]
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    started.set()
    results = await asyncio.gather(*tasks)
    assert sorted(results) == [False, True, True]
    assert bench.ledger.reserved(BudgetScope.USER, "pascal") == 0.0
    # Spent in full now: the next one is refused on what was spent alone.
    assert (await bench.gate.admit(bench.pascal, "orchestrator")).refused is not None


async def test_a_reservation_is_given_back_on_release() -> None:
    bench = await BudgetBench(
        BudgetsConfig(users={"pascal": BudgetLimit(day=0.1)}, reserve_usd=0.1)
    ).setup()
    held = await bench.gate.admit(bench.pascal, "orchestrator")
    assert held.refused is None
    assert (await bench.gate.admit(bench.pascal, "orchestrator")).refused is not None
    bench.gate.release(held)
    assert (await bench.gate.admit(bench.pascal, "orchestrator")).refused is None


async def test_the_estimate_follows_recent_turns_with_a_floor() -> None:
    bench = await BudgetBench(BudgetsConfig(reserve_usd=0.05)).setup()
    assert bench.estimate.usd() == 0.05
    await bench.spend(0.3)
    await bench.spend(0.1)
    assert round(bench.estimate.usd(), 6) == 0.2


async def test_a_paid_service_is_refused_when_it_would_go_past_the_limit() -> None:
    bench = await BudgetBench(BudgetsConfig(users={"pascal": BudgetLimit(day=1.0)})).setup()
    await bench.spend(0.95)
    assert await bench.gate.cannot_afford(bench.pascal, 0.04) is None
    status = await bench.gate.cannot_afford(bench.pascal, 0.167)
    assert status is not None and status.target == "pascal"

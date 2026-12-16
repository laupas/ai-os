from datetime import UTC, datetime, timedelta

from aios.config.budget_limit import BudgetLimit
from aios.config.budgets_config import BudgetsConfig
from aios.entities.budgets.budget_period import BudgetPeriod
from aios.entities.budgets.budget_scope import BudgetScope
from aios.entities.usage.turn_metrics import TurnMetrics
from tests.budgets.budget_bench import BudgetBench

USER = BudgetScope.USER


async def test_it_reads_the_log_once_and_then_counts_each_turn() -> None:
    bench = await BudgetBench().setup()
    await bench.log.record(bench.turn(1.0))
    await bench.log.record(bench.turn(0.5, at=bench.clock.now() - timedelta(days=3)))
    reads = 0
    original = bench.log.read

    async def counting(start, end):  # type: ignore[no-untyped-def]
        nonlocal reads
        reads += 1
        return await original(start, end)

    bench.log.read = counting  # type: ignore[method-assign]
    await bench.ledger.ready()
    await bench.ledger.ready()
    await bench.spend(0.25)
    assert reads == 1
    assert bench.ledger.spent(USER, "pascal", BudgetPeriod.DAY) == 1.25
    assert bench.ledger.spent(USER, "pascal", BudgetPeriod.MONTH) == 1.75


async def test_a_turn_recorded_before_the_first_check_is_counted_once() -> None:
    bench = await BudgetBench().setup()
    await bench.spend(2.0)  # in the log; the ledger has not read it yet
    await bench.ledger.ready()
    assert bench.ledger.spent(USER, "pascal", BudgetPeriod.DAY) == 2.0


async def test_turns_count_for_the_user_their_groups_the_agent_and_the_trigger() -> None:
    bench = await BudgetBench().setup()
    await bench.ledger.ready()
    await bench.spend(1.0, agent="research", trigger_id="morning")
    await bench.spend(2.0, user=bench.anna)
    day = BudgetPeriod.DAY
    assert bench.ledger.spent(USER, "pascal", day) == 1.0
    assert bench.ledger.spent(USER, "anna", day) == 2.0
    assert bench.ledger.spent(BudgetScope.GROUP, "family", day) == 3.0
    assert bench.ledger.spent(BudgetScope.AGENT, "research", day) == 1.0
    assert bench.ledger.spent(BudgetScope.AGENT, "orchestrator", day) == 2.0
    assert bench.ledger.spent(BudgetScope.TRIGGER, "morning", day) == 1.0


async def test_paid_services_count_with_claude() -> None:
    bench = await BudgetBench().setup()
    await bench.ledger.ready()
    turn = bench.turn(0.1).model_copy(
        update={"metrics": TurnMetrics(cost_usd=0.1, services={"images": 0.04})}
    )
    await bench.sink.record(turn)
    assert round(bench.ledger.spent(USER, "pascal", BudgetPeriod.DAY), 6) == 0.14


async def test_a_new_local_day_and_month_start_from_nothing() -> None:
    bench = await BudgetBench(
        BudgetsConfig(users={"pascal": BudgetLimit(day=1.0, month=10.0)})
    ).setup()
    # 23:59 in Zurich on 31 December is 22:59 UTC.
    bench.clock.at = datetime(2026, 12, 31, 22, 59, tzinfo=UTC)
    await bench.ledger.ready()
    await bench.spend(0.9)
    day, month = BudgetPeriod.DAY, BudgetPeriod.MONTH
    assert bench.ledger.spent(USER, "pascal", day) == 0.9
    bench.clock.advance(timedelta(minutes=2))  # 00:01 on 1 January in Zurich
    assert bench.ledger.spent(USER, "pascal", day) == 0.0
    assert bench.ledger.spent(USER, "pascal", month) == 0.0
    await bench.spend(0.3)
    assert bench.ledger.spent(USER, "pascal", month) == 0.3
    [status] = [s for s in bench.policy.statuses(bench.pascal) if s.period is day]
    assert status.period_start.isoformat() == "2027-01-01"


async def test_a_turn_just_after_local_midnight_is_in_the_new_day() -> None:
    bench = await BudgetBench().setup()
    bench.clock.at = datetime(2026, 12, 15, 23, 30, tzinfo=UTC)  # 00:30 on the 16th
    await bench.log.record(bench.turn(1.0, at=datetime(2026, 12, 15, 22, 30, tzinfo=UTC)))
    await bench.log.record(bench.turn(2.0, at=datetime(2026, 12, 15, 23, 10, tzinfo=UTC)))
    await bench.ledger.ready()
    assert bench.ledger.spent(USER, "pascal", BudgetPeriod.DAY) == 2.0
    assert bench.ledger.spent(USER, "pascal", BudgetPeriod.MONTH) == 3.0


async def test_months_before_the_last_are_forgotten() -> None:
    bench = await BudgetBench().setup()
    await bench.ledger.ready()
    await bench.spend(5.0)
    bench.clock.advance(timedelta(days=70))
    await bench.spend(1.0)
    days = bench.ledger._spent[(USER, "pascal")]  # noqa: SLF001
    assert min(days) >= datetime(2027, 1, 1).date()

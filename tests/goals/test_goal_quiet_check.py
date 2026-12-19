import asyncio
from datetime import timedelta

from aios.budgets.budget_trigger_gate import BudgetTriggerGate
from aios.config.budget_limit import BudgetLimit
from aios.config.budgets_config import BudgetsConfig
from aios.config.goals_config import GoalsConfig
from aios.config.triggers_config import TriggersConfig
from aios.entities.goals.goal_state import GoalState
from aios.entities.goals.goal_wait import GoalWait
from aios.entities.triggers.trigger import Trigger
from aios.entities.triggers.trigger_run import TriggerRun
from aios.entities.triggers.trigger_run_outcome import TriggerRunOutcome
from aios.goals.goal_check_prompt import GoalCheckPrompt
from aios.goals.goal_follow_ups import GoalFollowUps
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.triggers.trigger_loop import TriggerLoop
from aios.triggers.trigger_timing import TriggerTiming
from tests.budgets.budget_bench import BudgetBench
from tests.goals.goal_bench import NOW, GoalBench
from tests.triggers.test_quiet_trigger_runs import Behaviour, _all_clear, _conflict, _Quiet


class _Check:
    """A waiting goal whose follow-up is due, the real trigger runner with the quiet
    run behind it, and the one trigger loop that starts it."""

    async def setup(self) -> "_Check":
        self.quiet = await _Quiet().setup()
        self.bench = await GoalBench(self.quiet.world).setup()
        wait = GoalWait(on="the plumber's offer", expected_at=NOW + timedelta(hours=1))
        self.goal = await self.bench.goal(state=GoalState.WAITING, waiting_on=wait.model_dump())
        follow_ups = GoalFollowUps(
            self.bench.goals,
            self.bench.book,
            self.bench.world.users,
            self.bench.world.teams,
            GoalCheckPrompt(),
            self.quiet.log,
            self.bench.world.resolver,
            GoalsConfig,
        )
        triggers: Collection[Trigger] = Collection(
            CollectionDefinition(name="triggers", entity=Trigger), InMemoryDocumentStore()
        )
        self.loop = TriggerLoop(
            triggers,
            TriggerTiming(),
            self.quiet.runner,
            self.bench.clock,
            TriggersConfig,
            [follow_ups],
        )
        return self

    async def check(self, behaviour: Behaviour) -> TriggerRun:
        self.quiet.engine.behaviour = behaviour
        self.bench.clock.advance(timedelta(hours=2))  # type: ignore[attr-defined]
        await self.loop.tick()
        for _ in range(50):
            if all(r.outcome is not None for r in self.runs()) and self.runs():
                break
            await asyncio.sleep(0.01)
        await asyncio.sleep(0.01)  # `finished` after the run
        [run] = self.runs()
        return run

    def runs(self) -> list[TriggerRun]:
        return self.quiet.log.of(self.goal.check_trigger_id)


async def test_a_check_with_nothing_new_stays_quiet() -> None:
    c = await _Check().setup()

    run = await c.check(_all_clear)

    assert run.outcome is TriggerRunOutcome.QUIET
    assert run.trigger_id == f"goal:{c.goal.id}" and run.user_id == "alice"
    assert run.summary and run.conversation_id is None
    assert c.quiet.world.conversations.all() == []  # its hidden conversation is gone
    assert c.quiet.chat.opened == [] and c.quiet.chat.texts() == []  # nothing was sent
    assert c.quiet.engine.seen_hidden == [True]
    goal = c.bench.goals.get(c.goal.id)
    assert goal is not None and goal.state is GoalState.WAITING
    assert goal.next_check_at == NOW + timedelta(hours=2, days=2)


async def test_a_check_that_finds_something_reports_in_a_conversation_of_the_goal() -> None:
    c = await _Check().setup()

    run = await c.check(_conflict)

    assert run.outcome is TriggerRunOutcome.REPORTED
    conversation = c.quiet.world.conversations.get(run.conversation_id or "")
    assert conversation is not None and not conversation.hidden
    assert conversation.goal_id == c.goal.id
    assert conversation.title is not None and "Find a plumber" in conversation.title
    assert c.quiet.chat.texts() == ["Tomorrow 10:00 and 10:30 overlap."]


async def test_a_check_counts_against_budgets_like_a_trigger_run() -> None:
    c = await _Check().setup()
    budgets = await BudgetBench(BudgetsConfig(users={"alice": BudgetLimit(month=0.05)})).setup()
    c.quiet.runner._gate = BudgetTriggerGate(budgets.gate)  # noqa: SLF001
    await budgets.spend(0.06, user=c.quiet.world.alice)

    run = await c.check(_all_clear)

    assert run.outcome is TriggerRunOutcome.SKIPPED
    assert run.error == "over budget: user alice, month is used up"
    assert c.quiet.engine.seen_hidden == []  # no turn ran

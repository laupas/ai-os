from datetime import timedelta

from aios.budgets.budget_trigger_gate import BudgetTriggerGate
from aios.channels.channel_directory import ChannelDirectory
from aios.channels.thread_starter import ThreadStarter
from aios.cleanup.trigger_run_cleanup import TriggerRunCleanup
from aios.config.budget_limit import BudgetLimit
from aios.config.budgets_config import BudgetsConfig
from aios.conversations.conversation_delivery import ConversationDelivery
from aios.conversations.thread_opener import ThreadOpener
from aios.engine.agent_engine import AgentEngine, ProgressCallback, TextCallback
from aios.engine.turn_request import TurnRequest
from aios.engine.turn_result import TurnResult
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.triggers.trigger import Trigger
from aios.entities.triggers.trigger_run import TriggerRun
from aios.entities.triggers.trigger_run_outcome import TriggerRunOutcome
from aios.entities.triggers.trigger_run_start import TriggerRunStart
from aios.entities.usage.token_counts import TokenCounts
from aios.entities.usage.turn_metrics import TurnMetrics
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.triggers.trigger_run_log import TriggerRunLog
from aios.triggers.trigger_runner import TriggerRunner
from aios.workflows.workflow_skipped_error import WorkflowSkippedError
from tests.budgets.budget_bench import BudgetBench
from tests.fakes.fake_channel import FakeChannel
from tests.fakes.fake_workflow_starter import FakeWorkflowStarter
from tests.fakes.world import World


class _StartingChannel(FakeChannel, ThreadStarter):
    async def start_thread(self, address: str, text: str) -> ChannelBinding:
        return ChannelBinding(channel=self.name, address=address, thread=f"run-{text}")


class _MeteredEngine(AgentEngine):
    """Answers with what a real turn reports: a text and what it used."""

    def __init__(self, fail: str | None = None) -> None:
        self.fail = fail

    async def run_turn(
        self,
        request: TurnRequest,
        on_progress: ProgressCallback,
        on_text: TextCallback | None = None,
    ) -> TurnResult:
        if self.fail:
            raise TimeoutError(self.fail)
        tokens = TokenCounts(input=100, output=20)
        return TurnResult(text="Two meetings.", metrics=TurnMetrics(tokens=tokens, cost_usd=0.03))


async def _world(engine: AgentEngine | None = None) -> tuple[World, TriggerRunner, TriggerRunLog]:
    world = World(engine or _MeteredEngine())
    await world.setup()
    fake = _StartingChannel("fake")
    world.channels = ChannelDirectory({"fake": lambda: fake}, ["fake"])
    world.gateway._channels = world.channels
    world.gateway._delivery = ConversationDelivery(world.channels)
    runs: Collection[TriggerRun] = Collection(
        CollectionDefinition(name="trigger-runs", entity=TriggerRun), world.store
    )
    log = TriggerRunLog(runs, world.clock, world.ids)
    runner = TriggerRunner(
        world.users,
        ThreadOpener(world.channels),
        world.gateway,
        FakeWorkflowStarter(),
        runs=log,
    )
    return world, runner, log


def _trigger(**overrides: object) -> Trigger:
    data: dict[str, object] = {
        "id": "brief",
        "prompt": "brief me",
        "cron": ["0 7 * * *"],
        "user_id": "alice",
    }
    return Trigger.model_validate({**data, **overrides})


async def test_a_run_is_recorded_with_its_conversation_and_what_it_used() -> None:
    world, runner, log = await _world()

    await runner.run(_trigger())

    [run] = log.of("brief")
    assert run.outcome is TriggerRunOutcome.REPORTED
    assert run.started_by is TriggerRunStart.SCHEDULE
    assert run.tokens.total == 120 and run.cost_usd == 0.03
    assert run.finished_at is not None and run.finished_at > run.started_at
    conversation = world.conversations.get(run.conversation_id or "")
    assert conversation is not None and conversation.trigger_id == "brief"


async def test_a_failed_turn_is_recorded_as_failed_with_why() -> None:
    world, runner, log = await _world(_MeteredEngine(fail="the agent worked too long"))

    await runner.run(_trigger(), started_by=TriggerRunStart.CONSOLE)

    [run] = log.of("brief")
    assert run.outcome is TriggerRunOutcome.FAILED
    assert run.error == "the agent worked too long"
    assert run.started_by is TriggerRunStart.CONSOLE
    assert run.conversation_id is not None  # where it says so


async def test_a_run_that_cannot_happen_is_recorded_rather_than_only_logged() -> None:
    world, runner, log = await _world()
    await runner.run(_trigger(id="gone", user_id="nobody"))

    assert log.of("gone")[0].outcome is TriggerRunOutcome.FAILED
    assert "nobody" in (log.of("gone")[0].error or "")
    # Bob has no account on any channel that starts a thread here.
    bob = world.users.get("bob")
    assert bob is not None
    await world.users.put(bob.model_copy(update={"accounts": []}))
    await runner.run(_trigger(id="unreachable", user_id="bob"))
    assert log.of("unreachable")[0].error == "Bob cannot be reached on any channel"


async def test_a_workflow_trigger_records_the_run_it_started() -> None:
    _, runner, log = await _world()
    trigger = _trigger(prompt="", workflow="greet")

    await runner.run(trigger, '{"name": "x"}', TriggerRunStart.WEBHOOK)

    [run] = log.of("brief")
    assert (run.outcome, run.workflow_run_id) == (TriggerRunOutcome.REPORTED, "run1")
    assert run.started_by is TriggerRunStart.WEBHOOK and run.conversation_id is None


async def test_a_trigger_s_runs_are_listed_latest_first_and_cleaned_up() -> None:
    world, runner, log = await _world()
    for _ in range(3):
        await runner.run(_trigger())
    runs = log.of("brief")
    assert len(runs) == 3 and runs[0].started_at > runs[-1].started_at
    assert len(log.of("brief", 1)) == 1

    cleanup = TriggerRunCleanup(log._runs)  # type: ignore[attr-defined]
    middle = runs[1].finished_at
    assert middle is not None
    assert await cleanup.clean(middle + timedelta(microseconds=1)) == 2
    assert [r.id for r in log.of("brief")] == [runs[0].id]


async def test_a_renamed_trigger_keeps_its_runs_and_conversations() -> None:
    from aios.renames.conversation_references import ConversationReferences
    from aios.renames.rename_kind import RenameKind
    from aios.renames.trigger_run_references import TriggerRunReferences

    world, runner, log = await _world()
    await runner.run(_trigger())
    runs = TriggerRunReferences(log._runs)  # type: ignore[attr-defined]
    conversations = ConversationReferences(world.conversations)
    assert runs.uses(RenameKind.TRIGGER, "brief") == ["1 run"]
    assert conversations.uses(RenameKind.TRIGGER, "brief") == ["1 conversation"]

    await runs.apply(RenameKind.TRIGGER, "brief", "morning")
    await conversations.apply(RenameKind.TRIGGER, "brief", "morning")

    [run] = log.of("morning")
    assert world.conversations.get(run.conversation_id or "").trigger_id == "morning"  # type: ignore[union-attr]
    assert runs.uses(RenameKind.AGENT, "morning") == []


async def test_a_run_over_budget_is_skipped_and_recorded_as_such() -> None:
    world, runner, log = await _world()
    bench = await BudgetBench(BudgetsConfig(triggers={"brief": BudgetLimit(month=0.05)})).setup()
    runner._gate = BudgetTriggerGate(bench.gate)  # noqa: SLF001
    await bench.spend(0.06, user=world.alice, trigger_id="brief")
    before = len(world.conversations.all())

    await runner.run(_trigger())

    [run] = log.of("brief")
    assert run.outcome is TriggerRunOutcome.SKIPPED
    assert run.error == "over budget: trigger brief, month is used up"
    assert run.conversation_id is None
    assert len(world.conversations.all()) == before  # nothing was opened
    # Another trigger of the same user is not held to this one's budget.
    await runner.run(_trigger(id="other"))
    assert log.of("other")[0].outcome is TriggerRunOutcome.REPORTED


async def test_a_workflow_a_budget_holds_back_makes_the_trigger_run_skipped() -> None:
    _, runner, log = await _world()
    starter = FakeWorkflowStarter()
    skipped = FakeWorkflowStarter._run("greet", User(id="alice", name="A"), {}, "run9")  # noqa: SLF001

    async def refuse(*_args, **_kwargs):  # type: ignore[no-untyped-def]
        raise WorkflowSkippedError("over budget: user alice, day is used up", skipped)

    starter.start = refuse  # type: ignore[method-assign]
    runner._workflows = starter  # noqa: SLF001

    await runner.run(_trigger(prompt="", workflow="greet"))

    [run] = log.of("brief")
    assert (run.outcome, run.workflow_run_id) == (TriggerRunOutcome.SKIPPED, "run9")
    assert "over budget" in (run.error or "")

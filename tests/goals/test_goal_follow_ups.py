import asyncio
from datetime import date, timedelta

from aios.config.goals_config import GoalsConfig
from aios.config.triggers_config import TriggersConfig
from aios.conversations.thread_opener import ThreadOpener
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.goals.goal import Goal
from aios.entities.goals.goal_state import GoalState
from aios.entities.goals.goal_wait import GoalWait
from aios.entities.triggers.trigger import Trigger
from aios.entities.users.reach_kind import ReachKind
from aios.entities.users.user import User
from aios.goals.goal_actor import GoalActor
from aios.goals.goal_change import GoalChange
from aios.goals.goal_check_prompt import GoalCheckPrompt
from aios.goals.goal_follow_ups import GoalFollowUps
from aios.goals.goal_overdue_notice import GoalOverdueNotice
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.triggers.trigger_loop import TriggerLoop
from aios.triggers.trigger_runner import TriggerRunner
from aios.triggers.trigger_timing import TriggerTiming
from tests.goals.goal_bench import NOW, GoalBench


class _RecordingRunner(TriggerRunner):
    def __init__(self) -> None:
        self.ran: list[Trigger] = []
        self.hold: asyncio.Event | None = None

    async def run(self, trigger: Trigger) -> None:  # type: ignore[override]
        self.ran.append(trigger)
        if self.hold is not None:
            await self.hold.wait()


class _Threads(ThreadOpener):
    def __init__(self) -> None:
        self.opened: list[tuple[str, str, ReachKind]] = []

    async def open(  # type: ignore[override]
        self, user: User, title: str, channels=None, *, kind=ReachKind.RUNS, skip=None
    ) -> list[ChannelBinding]:
        self.opened.append((user.id, title, kind))
        return []


class _Place:
    def __init__(self, bench: GoalBench) -> None:
        self.bench = bench
        self.runner = _RecordingRunner()
        self.threads = _Threads()
        self.triggers: Collection[Trigger] = Collection(
            CollectionDefinition(name="triggers", entity=Trigger), InMemoryDocumentStore()
        )

    def loop(self) -> TriggerLoop:
        """A loop as ai-os starts it; a second one is a restart over the same data."""
        b = self.bench
        overdue = GoalOverdueNotice(
            b.goals, b.book, b.world.users, self.threads, lambda: "Europe/Zurich", "https://x"
        )
        follow_ups = GoalFollowUps(
            b.goals,
            b.book,
            b.world.users,
            b.world.teams,
            GoalCheckPrompt(),
            b.run_log,
            b.world.resolver,
            lambda: GoalsConfig(recheck_days=2),
            overdue,
        )
        return TriggerLoop(
            self.triggers, TriggerTiming(), self.runner, b.clock, TriggersConfig, [follow_ups]
        )


async def _settle() -> None:
    for _ in range(3):
        await asyncio.sleep(0)


async def _waiting(bench: GoalBench, hours: float = 1, **fields: object) -> Goal:
    wait = GoalWait(on="the plumber's offer", expected_at=NOW + timedelta(hours=hours))
    return await bench.goal(state=GoalState.WAITING, waiting_on=wait.model_dump(), **fields)


async def test_a_due_follow_up_fires_exactly_once_across_ticks_and_restarts() -> None:
    bench = await GoalBench().setup()
    goal = await _waiting(bench)
    place = _Place(bench)
    loop = place.loop()

    await loop.tick()  # not due yet
    await _settle()
    assert place.runner.ran == []

    bench.clock.advance(timedelta(hours=2))  # type: ignore[attr-defined]
    for _ in range(3):
        await loop.tick()
        await _settle()
    await place.loop().tick()  # ai-os restarted
    await _settle()

    [run] = place.runner.ran
    assert run.id == f"goal:{goal.id}" and run.quiet and run.user_id == "alice"
    assert goal.id in run.prompt and "the plumber's offer" in run.prompt
    stored = bench.goals.get(goal.id)
    assert stored is not None
    assert stored.next_check_at == NOW + timedelta(hours=2, days=2)  # the next one is later
    assert stored.log[-1].text == "Follow-up check started."


async def test_a_goal_that_keeps_waiting_is_checked_again_after_recheck_days() -> None:
    bench = await GoalBench().setup()
    await _waiting(bench)
    place = _Place(bench)
    loop = place.loop()

    bench.clock.advance(timedelta(hours=2))  # type: ignore[attr-defined]
    await loop.tick()
    await _settle()
    bench.clock.advance(timedelta(days=1))  # type: ignore[attr-defined]
    await loop.tick()
    await _settle()
    assert len(place.runner.ran) == 1
    bench.clock.advance(timedelta(days=1, minutes=1))  # type: ignore[attr-defined]
    await loop.tick()
    await _settle()

    assert len(place.runner.ran) == 2


async def test_ending_a_goal_stops_its_follow_ups() -> None:
    bench = await GoalBench().setup()
    for state in (GoalState.DONE, GoalState.DROPPED):
        goal = await _waiting(bench)
        await bench.book.change(goal.id, GoalChange(state=state), GoalActor(author="alice"))
    place = _Place(bench)

    bench.clock.advance(timedelta(days=5))  # type: ignore[attr-defined]
    await place.loop().tick()
    await _settle()

    assert place.runner.ran == []


async def test_a_goal_that_no_longer_waits_is_not_checked() -> None:
    bench = await GoalBench().setup()
    goal = await _waiting(bench)
    await bench.book.change(goal.id, GoalChange(state=GoalState.WORKING), GoalActor(author="alice"))
    place = _Place(bench)

    bench.clock.advance(timedelta(days=1))  # type: ignore[attr-defined]
    await place.loop().tick()
    await _settle()

    assert place.runner.ran == []


async def test_a_check_still_going_is_not_started_twice() -> None:
    bench = await GoalBench().setup()
    goal = await _waiting(bench)
    place = _Place(bench)
    place.runner.hold = asyncio.Event()
    loop = place.loop()

    bench.clock.advance(timedelta(hours=2))  # type: ignore[attr-defined]
    await loop.tick()
    await _settle()
    stored = bench.goals.get(goal.id)
    assert stored is not None
    # Due again while the first check still runs (someone set an earlier date).
    await bench.goals.put(stored.model_copy(update={"next_check_at": NOW}))
    await loop.tick()
    await _settle()

    assert len(place.runner.ran) == 1
    again = bench.goals.get(goal.id)
    assert again is not None and again.next_check_at == NOW  # left for after it ended
    place.runner.hold.set()
    await _settle()
    await loop.tick()
    await _settle()
    assert len(place.runner.ran) == 2


async def test_a_teams_goal_is_checked_as_its_maker_only_while_they_are_in_the_team() -> None:
    bench = await GoalBench().setup()
    goal = await _waiting(bench, owner="team:home", by="carol")
    place = _Place(bench)
    bench.clock.advance(timedelta(hours=2))  # type: ignore[attr-defined]

    await place.loop().tick()
    await _settle()
    [run] = place.runner.ran
    assert (run.user_id, run.team_id) == ("carol", "home")

    await bench.world.users.put(bench.carol.model_copy(update={"team_ids": []}))
    bench.clock.advance(timedelta(days=3))  # type: ignore[attr-defined]
    await place.loop().tick()
    await _settle()

    assert len(place.runner.ran) == 1
    stored = bench.goals.get(goal.id)
    assert stored is not None and stored.next_check_at is None
    assert "no longer in the team" in stored.log[-1].text


async def test_an_overdue_goal_is_told_to_its_owner_once_on_their_runs_route() -> None:
    bench = await GoalBench().setup()
    goal = await bench.goal(due_on="2026-12-18", owner="team:home", by="carol")
    place = _Place(bench)
    loop = place.loop()

    for _ in range(3):
        await loop.tick()
        await _settle()
    await place.loop().tick()
    await _settle()

    assert sorted(user for user, _, _ in place.threads.opened) == ["bob", "carol"]
    assert {kind for _, _, kind in place.threads.opened} == {ReachKind.RUNS}
    assert all(f"https://x/#/goals/{goal.id}" in text for _, text, _ in place.threads.opened)
    assert place.runner.ran == []  # no agent turn

    place.threads.opened.clear()
    await bench.book.change(
        goal.id, GoalChange(due_on=date(2026, 12, 18)), GoalActor(author="carol")
    )
    await loop.tick()
    assert place.threads.opened == []  # the same date: told already
    await bench.book.change(
        goal.id, GoalChange(due_on=date(2026, 12, 17)), GoalActor(author="carol")
    )
    await loop.tick()
    assert len(place.threads.opened) == 2


async def test_a_goal_due_today_or_ended_is_not_overdue() -> None:
    bench = await GoalBench().setup()
    await bench.goal(due_on="2026-12-19")
    ended = await bench.goal(due_on="2026-12-01")
    await bench.book.change(ended.id, GoalChange(state=GoalState.DONE), GoalActor(author="alice"))
    place = _Place(bench)

    await place.loop().tick()

    assert place.threads.opened == []

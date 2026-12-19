from datetime import timedelta

from aios.cleanup.goal_cleanup import GoalCleanup
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.goals.goal_state import GoalState
from aios.goals.goal_actor import GoalActor
from aios.goals.goal_change import GoalChange
from aios.renames.goal_references import GoalReferences
from aios.renames.rename_kind import RenameKind
from tests.goals.goal_bench import NOW, GoalBench


async def test_only_goals_that_ended_before_the_retention_are_deleted() -> None:
    bench = await GoalBench().setup()
    done = await bench.goal(title="done long ago")
    dropped = await bench.goal(title="dropped long ago")
    fresh = await bench.goal(title="done yesterday")
    old_but_open = await bench.goal(title="open for ages")
    conversation = await bench.world.resolver.resolve(
        ChannelBinding(channel="fake", address="alice", thread="t"), bench.world.alice
    )
    await bench.book.attach(conversation.id, done.id, GoalActor(author="alice"))
    for goal, state in ((done, GoalState.DONE), (dropped, GoalState.DROPPED)):
        await bench.book.change(goal.id, GoalChange(state=state), GoalActor(author="alice"))
    bench.clock.advance(timedelta(days=30))  # type: ignore[attr-defined]
    await bench.book.change(fresh.id, GoalChange(state=GoalState.DONE), GoalActor(author="alice"))

    removed = await GoalCleanup(bench.goals, bench.world.conversations).clean(
        NOW + timedelta(days=10)
    )

    assert removed == 2
    assert {g.id for g in bench.goals.all()} == {fresh.id, old_but_open.id}
    kept = bench.world.conversations.get(conversation.id)
    assert kept is not None and kept.goal_id is None  # the conversation stays, off the goal


async def test_renaming_an_agent_follows_into_its_goals() -> None:
    bench = await GoalBench().setup()
    goal = await bench.goal(agent="assistant")
    references = GoalReferences(bench.goals)

    assert references.uses(RenameKind.AGENT, "assistant") == ["1 goal"]
    assert references.uses(RenameKind.TRIGGER, "assistant") == []
    await references.apply(RenameKind.AGENT, "assistant", "helper")

    stored = bench.goals.get(goal.id)
    assert stored is not None and stored.agent == "helper"

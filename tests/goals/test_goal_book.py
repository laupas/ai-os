from datetime import date, timedelta

from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.goals.goal_log_kind import GoalLogKind
from aios.entities.goals.goal_state import GoalState
from aios.entities.goals.goal_wait import GoalWait
from aios.entities.workflows.workflow_run import WorkflowRun
from aios.goals.goal_actor import GoalActor
from aios.goals.goal_change import GoalChange
from tests.goals.goal_bench import NOW, GoalBench


async def _conversation(bench: GoalBench, trigger_id: str | None = None) -> str:
    conversation = await bench.world.resolver.resolve(
        ChannelBinding(channel="fake", address="alice", thread="t1"), bench.world.alice
    )
    if trigger_id is not None:
        await bench.world.resolver.update(conversation.id, trigger_id=trigger_id)
    return conversation.id


async def test_waiting_sets_the_first_follow_up_to_when_it_was_expected() -> None:
    bench = await GoalBench().setup()
    goal = await bench.goal()
    expected = NOW + timedelta(days=3)

    waiting = await bench.book.change(
        goal.id,
        GoalChange(waiting_on=GoalWait(on="the plumber's offer", expected_at=expected)),
        GoalActor(author="alice"),
    )

    assert waiting is not None
    assert waiting.state is GoalState.WAITING  # waiting on something makes it wait
    assert waiting.next_check_at == expected
    assert [e.kind for e in waiting.log] == [
        GoalLogKind.CREATED,
        GoalLogKind.WAITING,
        GoalLogKind.STATE,
    ]


async def test_ending_a_goal_stops_its_follow_ups_and_reopening_clears_the_end() -> None:
    bench = await GoalBench().setup()
    wait = GoalWait(on="Helvetia", expected_at=NOW + timedelta(days=1))
    goal = await bench.goal(state=GoalState.WAITING, waiting_on=wait.model_dump())
    assert goal.next_check_at == wait.expected_at

    for state in (GoalState.DONE, GoalState.DROPPED):
        ended = await bench.book.change(goal.id, GoalChange(state=state), GoalActor(author="alice"))
        assert ended is not None
        assert ended.next_check_at is None and ended.ended_at == NOW

    reopened = await bench.book.change(
        goal.id, GoalChange(state=GoalState.WAITING), GoalActor(author="alice")
    )
    assert reopened is not None
    assert reopened.ended_at is None and reopened.next_check_at == wait.expected_at


async def test_moving_the_due_date_lets_the_overdue_notice_go_again() -> None:
    bench = await GoalBench().setup()
    goal = await bench.goal(due_on="2026-12-01")
    assert await bench.book.noticed_overdue(goal.id, NOW) is not None
    assert await bench.book.noticed_overdue(goal.id, NOW) is None  # once

    moved = await bench.book.change(
        goal.id, GoalChange(due_on=date(2026, 12, 24)), GoalActor(author="alice")
    )

    assert moved is not None and moved.overdue_noticed_at is None


async def test_a_change_from_a_conversation_links_it_and_attaches_it() -> None:
    bench = await GoalBench().setup()
    goal = await bench.goal()
    conversation_id = await _conversation(bench, trigger_id="morning-brief")
    await bench.workflow_runs.put(
        WorkflowRun(
            id="run1",
            workflow="invoices",
            definition={},
            user_id="alice",
            started_by="alice",
            conversation_id=conversation_id,
            created_at=NOW,
            updated_at=NOW,
        )
    )
    actor = GoalActor(author="alice", agent="assistant", conversation_id=conversation_id)

    changed = await bench.book.change(goal.id, GoalChange(note="Called two plumbers."), actor)

    assert changed is not None
    note = next(e for e in changed.log if e.kind is GoalLogKind.NOTE)
    assert (note.author, note.agent, note.text) == ("alice", "assistant", "Called two plumbers.")
    assert (note.conversation_id, note.trigger_id, note.workflow_run_id, note.workflow) == (
        conversation_id,
        "morning-brief",
        "run1",
        "invoices",
    )
    conversation = bench.world.conversations.get(conversation_id)
    assert conversation is not None and conversation.goal_id == goal.id


async def test_attaching_moves_a_conversation_between_goals_with_a_line_on_both() -> None:
    bench = await GoalBench().setup()
    first, second = await bench.goal(title="A"), await bench.goal(title="B")
    conversation_id = await _conversation(bench)

    await bench.book.attach(conversation_id, first.id, GoalActor(author="alice"))
    await bench.book.attach(conversation_id, second.id, GoalActor(author="alice"))

    conversation = bench.world.conversations.get(conversation_id)
    assert conversation is not None and conversation.goal_id == second.id
    left, joined = bench.goals.get(first.id), bench.goals.get(second.id)
    assert left is not None and joined is not None
    assert left.log[-1].text == "Conversation detached."
    assert joined.log[-1].text == "Conversation attached."


async def test_the_log_keeps_the_newest_lines() -> None:
    bench = await GoalBench().setup()
    goal = await bench.goal()
    for n in range(goal.MAX_LOG + 5):
        goal = await bench.book.change(goal.id, GoalChange(note=f"n{n}"), GoalActor(author="alice"))  # type: ignore[assignment,union-attr]

    assert len(goal.log) == goal.MAX_LOG
    assert goal.log[-1].text == f"n{goal.MAX_LOG + 4}"


async def test_a_change_from_a_hidden_check_names_the_check_not_its_conversation() -> None:
    bench = await GoalBench().setup()
    goal = await bench.goal()
    conversation_id = await _conversation(bench, trigger_id=goal.check_trigger_id)
    await bench.world.resolver.update(conversation_id, hidden=True)
    actor = GoalActor(author="alice", agent="assistant", conversation_id=conversation_id)

    changed = await bench.book.change(goal.id, GoalChange(note="No reply yet."), actor)

    assert changed is not None
    note = changed.log[-1]
    assert (note.conversation_id, note.trigger_id) == (None, goal.check_trigger_id)
    conversation = bench.world.conversations.get(conversation_id)
    assert conversation is not None and conversation.goal_id is None

from datetime import timedelta

import pytest

from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.entities.agents.agent import Agent
from aios.entities.approvals.approval import Approval
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.goals.goal_log_kind import GoalLogKind
from aios.entities.goals.goal_state import GoalState
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.goals.goal_approver_check import GoalApproverCheck
from aios.goals.goal_text import GoalText
from aios.tools.goal_approval_rule import GoalApprovalRule
from aios.tools.goal_create_tool import GoalCreateTool
from aios.tools.goal_get_tool import GoalGetTool
from aios.tools.goal_list_tool import GoalListTool
from aios.tools.goal_update_tool import GoalUpdateTool
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError
from tests.goals.goal_bench import NOW, GoalBench

CREATE = "mcp__aios__goal_create"
UPDATE = "mcp__aios__goal_update"


async def _bench() -> GoalBench:
    bench = await GoalBench().setup()
    await bench.world.agents.put(Agent(id="assistant", description="Helps.", prompt="Helps."))
    return bench


async def _context(bench: GoalBench, user: User, hidden: bool = False) -> ToolContext:
    binding = ChannelBinding(channel="fake", address=user.id, thread="t")
    conversation = await bench.world.resolver.resolve(binding, user)
    if hidden:
        await bench.world.resolver.update(conversation.id, hidden=True)
    return ToolContext(
        conversation_id=conversation.id, user=user, binding=binding, agent="assistant"
    )


def _rule(bench: GoalBench) -> GoalApprovalRule:
    return GoalApprovalRule(bench.owners, bench.world.conversations)


def _call(user: User, conversation_id: str, tool: str = CREATE, **tool_input: object) -> ToolCall:
    return ToolCall(
        tool_name=tool,
        tool_input={"title": "Renew the passport", **tool_input},
        user=user,
        conversation_id=conversation_id,
        agent="assistant",
    )


def _tools(bench: GoalBench) -> tuple[GoalCreateTool, GoalUpdateTool, GoalListTool, GoalGetTool]:
    text = GoalText(bench.world.users, bench.world.teams)
    agents = bench.world.agents
    return (
        GoalCreateTool(bench.book, bench.owners, agents),
        GoalUpdateTool(bench.goals, bench.book, bench.access, text, agents),
        GoalListTool(bench.goals, bench.access, text),
        GoalGetTool(bench.goals, bench.access, text, bench.run_log),
    )


async def test_creating_ones_own_goal_is_asked_of_the_turns_user_who_may_answer_it() -> None:
    bench = await _bench()
    context = await _context(bench, bench.carol)

    decision = _rule(bench).evaluate(
        _call(bench.carol, context.conversation_id, due_on="2027-01-31")
    )

    assert decision is not None and decision.verdict is PolicyVerdict.ASK
    assert decision.preview is not None and decision.preview.title == "Keep track of this goal?"
    assert decision.change is not None and decision.change.document == {"asked_of": "carol"}
    approval = Approval(
        id="a",
        conversation_id=context.conversation_id,
        binding=context.binding,
        question=decision.question,
        options=["Yes", "No"],
        approver_permission=decision.approver_permission,
        change=decision.change,
        created_at=NOW,
    )
    bench.world.approver_checks.append(GoalApproverCheck())
    # Carol holds only `chat`, yet the question is hers; Bob may not answer it.
    assert not bench.world.authorizer.has(bench.carol, Permission.APPROVE)
    assert bench.world.approval_service.may_answer(bench.carol, approval)
    assert not bench.world.approval_service.may_answer(bench.world.bob, approval)


async def test_a_goal_for_an_untrusted_other_is_asked_of_an_approver() -> None:
    bench = await _bench()
    context = await _context(bench, bench.dora)

    decision = _rule(bench).evaluate(_call(bench.dora, context.conversation_id, owner="Carol"))

    assert decision is not None and decision.verdict is PolicyVerdict.ASK
    assert decision.approver_permission is Permission.APPROVE
    assert decision.change is None  # nobody but an approver answers it


async def test_a_goal_for_nobody_or_in_a_hidden_run_is_refused() -> None:
    bench = await _bench()
    context = await _context(bench, bench.carol)
    hidden = await _context(bench, bench.world.alice, hidden=True)

    unknown = _rule(bench).evaluate(_call(bench.carol, context.conversation_id, owner="Zoe"))
    quiet = _rule(bench).evaluate(_call(bench.world.alice, hidden.conversation_id))

    assert unknown is not None and unknown.verdict is PolicyVerdict.DENY
    assert quiet is not None and quiet.verdict is PolicyVerdict.DENY


async def test_ending_a_goal_is_asked_but_other_updates_are_not() -> None:
    bench = await _bench()
    context = await _context(bench, bench.carol)
    hidden = await _context(bench, bench.world.alice, hidden=True)
    rule = _rule(bench)

    done = rule.evaluate(_call(bench.carol, context.conversation_id, UPDATE, id="g", state="done"))
    note = rule.evaluate(_call(bench.carol, context.conversation_id, UPDATE, id="g", note="x"))
    in_check = rule.evaluate(
        _call(bench.world.alice, hidden.conversation_id, UPDATE, id="g", note="x")
    )
    end_in_check = rule.evaluate(
        _call(bench.world.alice, hidden.conversation_id, UPDATE, id="g", state="dropped")
    )

    assert done is not None and done.verdict is PolicyVerdict.ASK
    assert done.change is not None and done.change.document == {"asked_of": "carol"}
    assert note is None and in_check is None  # a check may record what it found
    assert end_in_check is not None and end_in_check.verdict is PolicyVerdict.DENY


async def test_create_attaches_the_conversation_and_update_logs_with_links() -> None:
    bench = await _bench()
    create, update, _, get = _tools(bench)
    context = await _context(bench, bench.carol)

    said = await create.run(
        {
            "title": "Renew the passport",
            "due_on": "2027-01-31",
            "waiting_on": {
                "on": "the appointment letter",
                "expected_at": (NOW + timedelta(days=7)).isoformat(),
            },
            "agent": "assistant",
        },
        context,
    )
    [goal] = bench.goals.all()
    assert goal.id in said and goal.owner_user_id == "carol" and goal.created_by == "carol"
    assert goal.state is GoalState.WAITING and goal.next_check_at == NOW + timedelta(days=7)
    conversation = bench.world.conversations.get(context.conversation_id)
    assert conversation is not None and conversation.goal_id == goal.id

    await update.run({"id": goal.id, "note": "Booked for Jan 12.", "state": "working"}, context)

    stored = bench.goals.get(goal.id)
    assert stored is not None and stored.state is GoalState.WORKING
    assert stored.next_check_at is None  # no longer waiting
    note = next(e for e in stored.log if e.kind is GoalLogKind.NOTE)
    assert (note.author, note.agent, note.conversation_id) == (
        "carol",
        "assistant",
        context.conversation_id,
    )
    assert "Booked for Jan 12." in await get.run({"id": goal.id}, context)


async def test_tools_reach_only_goals_the_turns_user_may() -> None:
    bench = await _bench()
    _, update, listing, get = _tools(bench)
    mine = await bench.goal(by="carol", title="Carol's")
    team = await bench.goal(owner="team:home", by="carol", title="The home's")
    others = await bench.goal(by="dora", title="Dora's")
    bob = await _context(bench, bench.world.bob)

    listed = await listing.run({}, bob)

    assert team.title in listed and mine.title not in listed and others.title not in listed
    with pytest.raises(ToolError):
        await get.run({"id": others.id}, bob)
    with pytest.raises(ToolError):
        await update.run({"id": mine.id, "note": "x"}, bob)
    await update.run({"id": team.id, "note": "Bob was here."}, bob)  # his team's


async def test_create_refuses_an_unknown_agent_or_owner() -> None:
    bench = await _bench()
    create, *_ = _tools(bench)
    context = await _context(bench, bench.carol)

    with pytest.raises(ToolError):
        await create.run({"title": "x", "agent": "nobody"}, context)
    with pytest.raises(ToolError):
        await create.run({"title": "x", "owner": "Zoe"}, context)
    assert bench.goals.all() == []

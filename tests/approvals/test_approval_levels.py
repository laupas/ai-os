from datetime import UTC, datetime

from aios.approvals.approval_reach import ApprovalReach
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.permission import Permission
from tests.fakes.approval_world import ApprovalWorld

CAROL = ChannelAccount(channel="fake", address="carol")
BOB = ChannelAccount(channel="fake", address="bob")


def _approval(requester: str | None, **update: object) -> Approval:
    return Approval(
        id="q",
        conversation_id="c1",
        binding=ChannelBinding(channel="fake", address="x", thread="c1"),
        question="Send?",
        options=["Yes", "No"],
        requester_id=requester,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    ).model_copy(update=update)


async def _world() -> ApprovalWorld:
    a = await ApprovalWorld().setup()
    member = a.w.groups.get("member")
    assert member is not None
    bob = a.w.users.get("bob")
    assert bob is not None
    await a.w.users.put(bob.model_copy(update={"group_ids": ["member"]}))
    return a


def _user(a: ApprovalWorld, user_id: str):  # type: ignore[no-untyped-def]
    user = a.w.users.get(user_id)
    assert user is not None
    return user


async def test_ones_own_question_is_ones_own_to_answer() -> None:
    a = await _world()
    assert a.judge.reach(_user(a, "bob"), _approval("bob")) is ApprovalReach.MINE
    assert a.judge.reach(_user(a, "bob"), _approval("carol")) is None


async def test_a_team_approver_answers_their_teams_questions_while_in_it() -> None:
    a = await _world()
    carol = _user(a, "carol")
    assert a.judge.reach(carol, _approval("bob")) is ApprovalReach.TEAM
    assert a.judge.reach(carol, _approval("alice")) is None  # no shared team
    await a.w.users.put(_user(a, "bob").model_copy(update={"team_ids": []}))
    assert a.judge.reach(carol, _approval("bob")) is None


async def test_an_administrator_answers_everyones_only_while_activated() -> None:
    a = await _world()
    alice = _user(a, "alice")
    assert a.judge.reach(alice, _approval("bob")) is ApprovalReach.ALL
    assert a.judge.reach(alice, _approval(None)) is ApprovalReach.ALL
    a.w.activations.enforced = True
    assert a.judge.reach(alice, _approval("bob")) is None
    assert a.judge.reach(alice, _approval("alice")) is ApprovalReach.MINE  # approve, standing


async def test_a_question_for_nobody_is_an_administrators() -> None:
    a = await _world()
    assert a.judge.reach(_user(a, "carol"), _approval(None)) is None
    assert a.judge.reach(_user(a, "bob"), _approval(None)) is None


async def test_approve_does_not_answer_a_configuration_change() -> None:
    a = await _world()
    change = ApprovalChange(kind="agents", name="x", action="delete")
    question = _approval("bob", approver_permission=Permission.ADMINISTER, change=change)
    assert a.judge.reach(_user(a, "bob"), question) is None
    assert a.judge.reach(_user(a, "carol"), question) is None


async def test_answering_checks_the_same_way_on_every_channel() -> None:
    a = await _world()
    await a.conversation("c1", "bob")
    task, approval = await a.ask("c1", requester_id="alice")
    assert not await a.service.answer(approval.id, "Yes", CAROL)  # Alice is not in her team
    assert not await a.service.answer(approval.id, "Yes", BOB)
    task.cancel()
    task, approval = await a.ask("c1", requester_id="bob")
    assert await a.service.answer(approval.id, "Yes", BOB)
    assert await task == "Yes"
    task, approval = await a.ask("c1", requester_id="bob")
    assert await a.service.answer(approval.id, "Yes", CAROL)
    assert await task == "Yes"
    audited = await a.audit()
    assert any("|Carol|Yes: Allow it?; for Bob" in e for e in audited), audited


async def test_a_visitor_is_nobody_to_ask_for() -> None:
    a = await _world()
    guest = _user(a, "bob").model_copy(
        update={"id": "guest", "accounts": [ChannelAccount(channel="embed", address="v")]}
    )
    await a.w.users.put(guest)
    await a.conversation("c1", "guest")
    task, approval = await a.ask("c1", requester_id="guest")
    assert approval.requester_id is None
    task.cancel()

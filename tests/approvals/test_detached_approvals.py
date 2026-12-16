import asyncio

from aios.approvals.approval_listener import ApprovalListener
from aios.approvals.approval_service import ApprovalService
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_status import ApprovalStatus
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.permission import Permission
from tests.fakes.world import World

BINDING = ChannelBinding(channel="fake", address="bob", thread="t1")
ALICE = ChannelAccount(channel="fake", address="alice")
BOB = ChannelAccount(channel="fake", address="bob")


class Recorder(ApprovalListener):
    def __init__(self) -> None:
        self.answers: list[Approval] = []

    async def answered(self, approval: Approval) -> None:
        self.answers.append(approval)


async def _world() -> tuple[World, ApprovalService, Recorder]:
    world = await World().setup()
    recorder = Recorder()
    service = ApprovalService(
        world.approvals,
        world.users,
        world.authorizer,
        world.channels,
        world.clock,
        world.ids,
        lambda: 5,
        listeners=[recorder],
    )
    return world, service, recorder


async def test_a_detached_approval_is_stored_but_shown_nowhere_in_its_conversation() -> None:
    world, service, _ = await _world()
    approval = await service.submit("c1", BINDING, "Add it?", "thing:1", Permission.ADMINISTER)
    assert approval.status is ApprovalStatus.PENDING and approval.options == ["Yes", "No"]
    assert world.channel.sent == []
    # A "yes" typed into the conversation is a message, not an answer to it.
    assert not await service.answer_from_text("c1", ALICE, "Yes")


async def test_the_listeners_get_the_answer_once_from_someone_who_may_give_it() -> None:
    world, service, recorder = await _world()
    approval = await service.submit("c1", BINDING, "Add it?", "thing:1", Permission.ADMINISTER)
    assert not await service.answer(approval.id, "Yes", BOB)  # Bob may not administer
    assert await service.answer(approval.id, "Yes", ALICE)
    assert not await service.answer(approval.id, "No", ALICE)  # answered already
    assert [(a.answer, a.answered_by) for a in recorder.answers] == [("Yes", "alice")]


async def test_a_turns_question_is_not_handed_to_the_listeners() -> None:
    world, service, recorder = await _world()
    asking = asyncio.create_task(service.request("c1", BINDING, "Send?", ["Yes", "No"]))
    await asyncio.sleep(0.01)
    [approval] = world.approvals.all()
    assert await service.answer(approval.id, "Yes", ALICE)
    assert await asking == "Yes" and recorder.answers == []


async def test_a_restart_expires_the_waiting_turns_but_keeps_detached_approvals() -> None:
    world, service, _ = await _world()
    detached = await service.submit("c1", BINDING, "Add?", "thing:1", Permission.ADMINISTER)
    await world.approvals.put(
        detached.model_copy(update={"id": "turn", "subject": None, "question": "Send?"})
    )
    await service.expire_pending()
    assert world.approvals.get("turn").status is ApprovalStatus.EXPIRED  # type: ignore[union-attr]
    assert world.approvals.get(detached.id).status is ApprovalStatus.PENDING  # type: ignore[union-attr]

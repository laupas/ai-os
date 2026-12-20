import asyncio

from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.approvals.approval_status import ApprovalStatus
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.permission import Permission
from tests.fakes.approval_world import ApprovalWorld

CAROL = ChannelAccount(channel="fake", address="carol")


async def _world() -> ApprovalWorld:
    a = await ApprovalWorld().setup()
    await a.conversation("c1", "bob")
    await a.conversation("c2", "bob")
    return a


async def test_a_second_approval_at_one_place_shows_both_as_one_batch() -> None:
    a = await _world()
    _, first = await a.ask("c1")
    assert a.buttons.batches == []
    _, second = await a.ask("c1")
    [(batch, shown)] = a.buttons.batches
    assert batch.approval_ids == [first.id, second.id]
    assert [x.id for x in shown] == batch.approval_ids
    assert a.batches.get(batch.id) is not None


async def test_approvals_at_different_places_are_not_batched() -> None:
    a = await _world()
    await a.ask("c1")
    await a.ask("c2")
    assert a.buttons.batches == []


async def test_approve_all_answers_each_and_records_each_and_the_batch() -> None:
    a = await _world()
    one, first = await a.ask("c1")
    two, second = await a.ask("c1")
    [(batch, _)] = a.buttons.batches
    outcome = await a.service.approve_all(batch.id, CAROL)
    assert outcome is not None and (outcome.approved, outcome.skipped) == (2, 0)
    assert await one == "Yes" and await two == "Yes"
    for approval in (first, second):
        stored = a.w.approvals.get(approval.id)
        assert stored is not None and stored.batch_id == batch.id and stored.answered_by == "carol"
    entries = await a.audit()
    assert len([e for e in entries if e.startswith(f"approvals|{first.id}|Carol|")]) == 1
    assert len([e for e in entries if e.startswith(f"approvals|{second.id}|Carol|")]) == 1
    assert any(e.startswith(f"approvals|approve all {batch.id}|Carol|Approved 2") for e in entries)
    decided = a.batches.get(batch.id)
    assert decided is not None and decided.decided_by == "carol"


async def test_approve_all_leaves_configuration_changes_and_what_is_not_yours() -> None:
    a = await _world()
    one, plain = await a.ask("c1")
    _, change = await a.ask(
        "c1",
        approver_permission=Permission.APPROVE,
        change=ApprovalChange(kind="agents", name="helper", action="delete"),
    )
    _, admin = await a.ask("c1", approver_permission=Permission.ADMINISTER)
    _, alices = await a.ask("c1", requester_id="alice")  # Carol shares no team with Alice
    # Only plain tool questions are batched on a channel.
    assert a.buttons.batches[-1][0].approval_ids == [plain.id, alices.id]
    outcome = await a.service.approve_listed([plain.id, change.id, admin.id, alices.id], CAROL)
    assert (outcome.approved, outcome.left_for_review, outcome.skipped) == (1, 2, 1)
    assert "2 left to review one by one" in outcome.text()
    assert await one == "Yes"
    for left in (change, admin, alices):
        stored = a.w.approvals.get(left.id)
        assert stored is not None and stored.status is ApprovalStatus.PENDING


async def test_approve_all_skips_what_was_answered_meanwhile() -> None:
    a = await _world()
    one, first = await a.ask("c1")
    _, _second = await a.ask("c1")
    batch = a.buttons.batches[-1][0]
    alice = ChannelAccount(channel="fake", address="alice")
    assert await a.service.answer(first.id, "No", alice)
    assert await one == "No"
    outcome = await a.service.approve_all(batch.id, CAROL)
    assert outcome is not None and (outcome.approved, outcome.skipped) == (1, 1)
    stored = a.w.approvals.get(first.id)
    assert stored is not None and stored.answer == "No"


async def test_a_later_batch_is_new_and_an_old_one_covers_only_its_own() -> None:
    a = await _world()
    await a.ask("c1")
    await a.ask("c1")
    old = a.buttons.batches[-1][0]
    _, third = await a.ask("c1")
    new = a.buttons.batches[-1][0]
    assert new.id != old.id and third.id in new.approval_ids
    assert third.id not in old.approval_ids
    await a.service.approve_all(old.id, CAROL)
    stored = a.w.approvals.get(third.id)
    assert stored is not None and stored.status is ApprovalStatus.PENDING


async def test_the_consoles_approve_all_is_a_batch_of_what_the_caller_saw() -> None:
    a = await _world()
    one, first = await a.ask("c1")
    two, second = await a.ask("c2")
    outcome = await a.service.approve_listed([first.id, second.id], CAROL)
    assert outcome.approved == 2
    await asyncio.gather(one, two)
    stored = a.w.approvals.get(first.id)
    assert stored is not None and stored.batch_id is not None
    assert a.batches.get(stored.batch_id) is not None


async def test_an_unknown_batch_answers_nothing() -> None:
    a = await _world()
    assert await a.service.approve_all("nope", CAROL) is None


async def test_an_agents_own_question_is_never_batched_nor_approved_with_the_rest() -> None:
    """`ask_human` wants to be read: neither batched on a channel nor answered Yes
    by "approve all", and the outcome names only what it approved."""
    a = await _world()
    tool, first = await a.ask("c1")
    asked, question = await a.ask("c1", voice_answerable=True)
    assert a.buttons.batches == []
    outcome = await a.service.approve_listed([first.id, question.id], CAROL)
    assert (outcome.approved, outcome.left_for_review) == (1, 1)
    assert outcome.approved_ids == [first.id]
    await tool
    stored = a.w.approvals.get(question.id)
    assert stored is not None and stored.status is ApprovalStatus.PENDING
    asked.cancel()

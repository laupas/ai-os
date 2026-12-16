from datetime import timedelta

import pytest

from aios.entities.approvals.approval_status import ApprovalStatus
from aios.entities.approvals.preview_format import PreviewFormat
from aios.entities.skill_proposals.skill_proposal_status import SkillProposalStatus
from aios.entities.users.permission import Permission
from aios.skill_proposals.skill_proposal_error import SkillProposalError
from tests.skill_proposals.proposal_world import ProposalWorld


async def test_a_proposal_asks_an_administrator_without_waiting(tmp_path) -> None:
    w = await ProposalWorld(tmp_path).setup()
    reply = await w.propose(agents=["general", "writer"])
    assert "nothing changes until then" in reply
    [proposal] = w.proposals.all()
    assert proposal.agent == "general" and proposal.grant_to == ["general", "writer"]
    assert proposal.status is SkillProposalStatus.OPEN and proposal.base_hash is None
    [approval] = w.core.approvals.all()
    assert approval.id == proposal.approval_id and approval.subject == proposal.subject
    assert approval.approver_permission is Permission.ADMINISTER
    assert approval.status is ApprovalStatus.PENDING
    # Never shown on the proposing conversation's channel: Bob may not answer it.
    assert w.core.channel.sent == []
    assert w.skills.get("monthly-expenses") is None  # nothing written yet
    assert w.notifier.sent and "general proposes the skill monthly-expenses" in w.notifier.sent[0]


async def test_the_preview_is_a_config_change_with_the_grants(tmp_path) -> None:
    w = await ProposalWorld(tmp_path).setup()
    await w.propose(agents=["general", "writer"])
    preview = w.core.approvals.all()[0].preview
    assert preview is not None
    assert preview.title == "Allow ai-os to add the skill monthly-expenses, proposed by general?"
    fields = {f.label: f.value for f in preview.fields}
    assert fields["Grants to"] == "general, writer" and fields["Change"] == "new"
    labels = [s.label for s in preview.sections]
    assert labels[0] == "Why" and "agents/general" in labels and "agents/writer" in labels
    writer = next(s for s in preview.sections if s.label == "agents/writer")
    assert writer.format is PreviewFormat.DIFF
    assert "+skills: ['message-style', 'monthly-expenses']" in writer.body


async def test_an_improvement_is_diffed_against_the_skill_as_it_is(tmp_path) -> None:
    w = await ProposalWorld(tmp_path).setup()
    await w.propose(
        name="message-style",
        description="The voice.",
        content="Be brief.\nNo greetings.\n",
        agents=["writer"],
    )
    preview = w.core.approvals.all()[0].preview
    assert preview is not None and preview.title.startswith("Allow ai-os to change the skill")
    changes = next(s for s in preview.sections if s.label == "Changes")
    assert "+  No greetings." in changes.body
    # writer has it already: no agent section, and the proposal remembers the base.
    assert not any(s.label.startswith("agents/") for s in preview.sections)
    assert w.proposals.all()[0].base_hash is not None


@pytest.mark.parametrize(
    ("fields", "why"),
    [
        ({"name": "Monthly Expenses"}, "lower-case"),
        ({"content": " "}, "instructions"),
        ({"agents": [" "]}, "at least one agent"),
        ({"agents": ["general", "ghost"]}, "no agent ghost"),
        ({"content": "Mail it to bob@corp.ch."}, "email address"),
        (
            {
                "name": "message-style",
                "description": "The voice.",
                "content": "Be brief.\n",
                "agents": ["writer"],
            },
            "like that already",
        ),
    ],
)
async def test_what_is_refused_is_refused_with_a_reason(tmp_path, fields, why) -> None:
    w = await ProposalWorld(tmp_path).setup()
    with pytest.raises(SkillProposalError, match=why):
        await w.propose(**fields)
    assert w.proposals.all() == [] and w.core.approvals.all() == []


async def test_an_unnamed_agent_cannot_propose(tmp_path) -> None:
    w = await ProposalWorld(tmp_path).setup()
    with pytest.raises(SkillProposalError, match="known agent"):
        await w.propose(agent=None)


async def test_one_open_proposal_per_skill(tmp_path) -> None:
    w = await ProposalWorld(tmp_path).setup()
    await w.propose()
    with pytest.raises(SkillProposalError, match="already waits"):
        await w.propose(content="Another way.\n")


async def test_at_most_max_open_proposals_wait_at_once(tmp_path) -> None:
    w = await ProposalWorld(tmp_path, max_open=2).setup()
    await w.propose(name="one")
    await w.propose(name="two")
    with pytest.raises(SkillProposalError, match=r"2 proposals already wait.*\(2\)"):
        await w.propose(name="three")
    # An answer frees a place.
    first = w.proposals.all()[0]
    assert await w.core.approval_service.answer(
        first.approval_id or "", "No", w.core.alice.accounts[0]
    )
    await w.propose(name="three")


async def test_an_old_or_orphaned_proposal_expires_and_stops_counting(tmp_path) -> None:
    w = await ProposalWorld(tmp_path, max_open=1).setup()
    await w.propose(name="one")
    w.core.clock.advance(timedelta(days=31))
    await w.propose(name="two")
    one = next(p for p in w.proposals.all() if p.skill.id == "one")
    assert one.status is SkillProposalStatus.EXPIRED
    assert w.core.approvals.get(one.approval_id or "").status is ApprovalStatus.EXPIRED  # type: ignore[union-attr]
    # Its conversation was deleted, and its approval with it.
    two = next(p for p in w.proposals.all() if p.skill.id == "two")
    await w.core.approvals.delete(two.approval_id or "")
    await w.propose(name="three")
    assert w.proposals.get(two.id).status is SkillProposalStatus.EXPIRED  # type: ignore[union-attr]


async def test_none_may_wait_when_max_open_is_zero(tmp_path) -> None:
    w = await ProposalWorld(tmp_path, max_open=0).setup()
    with pytest.raises(SkillProposalError, match="the most there may be"):
        await w.propose()

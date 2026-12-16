import subprocess

from aios.config_repo.change_author import ChangeAuthor
from aios.config_repo.current_author import CurrentAuthor
from aios.entities.approvals.approval import Approval
from aios.entities.skill_proposals.skill_proposal_status import SkillProposalStatus
from aios.entities.skills.skill import Skill
from tests.skill_proposals.proposal_world import ProposalWorld


async def _answer(w: ProposalWorld, answer: str) -> Approval:
    """Answers the open proposal as Alice (an owner) would in the console."""
    [proposal] = [p for p in w.proposals.all() if p.status is SkillProposalStatus.OPEN]
    assert await w.core.approval_service.answer(
        proposal.approval_id or "", answer, w.core.alice.accounts[0]
    )
    approval = w.core.approvals.get(proposal.approval_id or "")
    assert approval is not None
    await w.applier.answered(approval)
    return approval


async def test_yes_is_one_commit_by_ai_os_with_the_skill_and_its_grants(tmp_path) -> None:
    w = await ProposalWorld(tmp_path).setup()
    await w.propose(agents=["general", "writer"])
    head = w.repo.repo.log(".")[0]["subject"]
    # The answer arrives in Alice's console request, which signs her own edits.
    CurrentAuthor.set(ChangeAuthor(name="Alice", email="alice@example.com"))
    await _answer(w, "Yes")
    commits = w.repo.repo.log(".")
    new = commits[: next(i for i, c in enumerate(commits) if c["subject"] == head)]
    assert [c["subject"] for c in new] == [
        "skills/monthly-expenses: proposed by general, approved by Alice"
    ]
    assert new[0]["author"] == "ai-os"
    files = subprocess.run(
        ["git", "-C", str(w.repo.root), "show", "--name-only", "--format=", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    assert sorted(files) == [
        "agents/general.md",
        "agents/writer.md",
        "skills/monthly-expenses/SKILL.md",
    ]
    assert (w.repo.root / "skills" / "monthly-expenses" / "SKILL.md").exists()
    assert "monthly-expenses" in w.agents.get("general").skills  # type: ignore[union-attr]
    assert w.agents.get("writer").skills == ["message-style", "monthly-expenses"]  # type: ignore[union-attr]
    [proposal] = w.proposals.all()
    assert proposal.status is SkillProposalStatus.APPROVED and proposal.decided_by == "alice"


async def test_no_writes_nothing(tmp_path) -> None:
    w = await ProposalWorld(tmp_path).setup()
    await w.propose()
    before = len(w.repo.repo.log("."))
    await _answer(w, "No")
    assert len(w.repo.repo.log(".")) == before and w.skills.get("monthly-expenses") is None
    assert w.proposals.all()[0].status is SkillProposalStatus.DECLINED


async def test_a_skill_changed_since_the_proposal_is_not_overwritten(tmp_path) -> None:
    w = await ProposalWorld(tmp_path).setup()
    await w.propose(
        name="message-style", description="The voice.", content="Longer.\n", agents=["writer"]
    )
    edited = Skill(id="message-style", description="The voice.", content="Edited meanwhile.\n")
    await w.skills.save(edited)
    w.notifier.sent.clear()
    await _answer(w, "Yes")
    assert w.skills.get("message-style") == edited
    assert w.proposals.all()[0].status is SkillProposalStatus.STALE
    assert "changed since it was proposed" in w.notifier.sent[0]


async def test_an_agent_gone_since_the_proposal_makes_it_stale(tmp_path) -> None:
    w = await ProposalWorld(tmp_path).setup()
    await w.propose(agents=["general", "writer"])
    await w.agents.delete("writer")
    await _answer(w, "Yes")
    assert w.skills.get("monthly-expenses") is None
    assert w.proposals.all()[0].status is SkillProposalStatus.STALE


async def test_an_answer_counts_once_and_other_subjects_are_ignored(tmp_path) -> None:
    w = await ProposalWorld(tmp_path).setup()
    await w.propose()
    approval = await _answer(w, "Yes")
    commits = len(w.repo.repo.log("."))
    await w.applier.answered(approval)  # again: already decided
    await w.applier.answered(approval.model_copy(update={"subject": "something-else:1"}))
    assert len(w.repo.repo.log(".")) == commits

import asyncio
import contextvars
import logging

from aios.agents.agent_catalog import AgentCatalog
from aios.agents.catalog_error import CatalogError
from aios.agents.skill_catalog import SkillCatalog
from aios.approvals.approval_listener import ApprovalListener
from aios.common.clock import Clock
from aios.config_repo.git_document_store import GitDocumentStore
from aios.entities.approvals.approval import Approval
from aios.entities.skill_proposals.skill_proposal import SkillProposal
from aios.entities.skill_proposals.skill_proposal_status import SkillProposalStatus
from aios.entities.users.user import User
from aios.skill_proposals.skill_hash import SkillHash
from aios.skill_proposals.skill_proposal_notifier import SkillProposalNotifier
from aios.storage.collection import Collection

log = logging.getLogger(__name__)


class SkillProposalApplier(ApprovalListener):
    """Acts on an administrator's answer to a skill proposal. A yes writes the skill
    and gives it to the agents named, in one commit authored by ai-os (the change is
    an agent's, approved, never the approver's own edit).

    Applied only as approved: when the skill or an agent changed since the proposal
    was made, the diff the administrator saw no longer describes what would be
    written, so the proposal is stale and nothing is written.
    """

    def __init__(
        self,
        proposals: Collection[SkillProposal],
        skills: SkillCatalog,
        agents: AgentCatalog,
        store: GitDocumentStore,
        users: Collection[User],
        notifier: SkillProposalNotifier,
        clock: Clock,
    ) -> None:
        self._proposals = proposals
        self._skills = skills
        self._agents = agents
        self._store = store
        self._users = users
        self._notifier = notifier
        self._clock = clock

    async def answered(self, approval: Approval) -> None:
        proposal_id = SkillProposal.id_in(approval.subject)
        proposal = self._proposals.get(proposal_id) if proposal_id else None
        if proposal is None or proposal.status is not SkillProposalStatus.OPEN:
            return
        if approval.answer != "Yes":
            await self._decide(proposal, SkillProposalStatus.DECLINED, approval.answered_by)
            return
        problem = self._problem(proposal)
        if problem is not None:
            await self._decide(proposal, SkillProposalStatus.STALE, approval.answered_by)
            await self._tell(
                f"The skill proposal {proposal.skill.id} was approved but not applied: "
                f"{problem}. Nothing was changed."
            )
            return
        approver = self._users.get(approval.answered_by or "")
        # A fresh context: the answer arrives in the approver's request, whose
        # author would otherwise sign the commit.
        try:
            await asyncio.create_task(
                self._apply(proposal, approver.name if approver else "an administrator"),
                context=contextvars.Context(),
            )
        except Exception as exc:
            log.exception("could not apply skill proposal %s", proposal.id)
            await self._decide(proposal, SkillProposalStatus.STALE, approval.answered_by)
            await self._tell(
                f"The skill proposal {proposal.skill.id} was approved but could not be "
                f"saved: {exc}. Check the configuration repository."
            )
            return
        await self._decide(proposal, SkillProposalStatus.APPROVED, approval.answered_by)

    def _problem(self, proposal: SkillProposal) -> str | None:
        skill = proposal.skill
        if SkillHash.of(self._skills.get(skill.id)) != proposal.base_hash:
            return f"{skill.id} was changed since it was proposed"
        try:
            self._skills.check(skill)
        except CatalogError as exc:
            return str(exc)
        for name in proposal.grant_to:
            agent = self._agents.get(name)
            if agent is None:
                return f"the agent {name} is gone"
            try:
                self._agents.check(agent)
            except CatalogError as exc:
                return f"{name}: {exc}"
        return None

    async def _apply(self, proposal: SkillProposal, approver: str) -> None:
        skill = proposal.skill
        message = f"skills/{skill.id}: proposed by {proposal.agent}, approved by {approver}"
        async with self._store.batch(message):
            await self._skills.save(skill)
            for name in proposal.grant_to:
                agent = self._agents.get(name)
                if agent is not None and skill.id not in agent.skills:
                    await self._agents.save(
                        agent.model_copy(update={"skills": [*agent.skills, skill.id]})
                    )

    async def _decide(
        self, proposal: SkillProposal, status: SkillProposalStatus, by: str | None
    ) -> None:
        await self._proposals.put(
            proposal.model_copy(
                update={"status": status, "decided_by": by, "decided_at": self._clock.now()}
            )
        )

    async def _tell(self, text: str) -> None:
        try:
            await self._notifier.notify(text)
        except Exception:
            log.exception("could not tell the owners: %s", text)

from collections.abc import Callable
from datetime import timedelta

from aios.approvals.approval_service import ApprovalService
from aios.common.clock import Clock
from aios.config.skill_proposals_config import SkillProposalsConfig
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_status import ApprovalStatus
from aios.entities.skill_proposals.skill_proposal import SkillProposal
from aios.entities.skill_proposals.skill_proposal_status import SkillProposalStatus
from aios.storage.collection import Collection


class OpenSkillProposals:
    """The proposals waiting for an administrator. One nobody answered within
    `max_age_days`, or whose approval is gone (its conversation was deleted),
    expires here, on the way, so it stops counting against `max_open`."""

    def __init__(
        self,
        proposals: Collection[SkillProposal],
        approvals: Collection[Approval],
        service: ApprovalService,
        config: Callable[[], SkillProposalsConfig],
        clock: Clock,
    ) -> None:
        self._proposals = proposals
        self._approvals = approvals
        self._service = service
        self._config = config
        self._clock = clock

    async def all(self) -> list[SkillProposal]:
        oldest = self._clock.now() - timedelta(days=self._config().max_age_days)
        kept: list[SkillProposal] = []
        for proposal in self._proposals.filter(lambda p: p.status is SkillProposalStatus.OPEN):
            approval = self._approvals.get(proposal.approval_id or "")
            waiting = approval is not None and approval.status is ApprovalStatus.PENDING
            if waiting and proposal.created_at >= oldest:
                kept.append(proposal)
                continue
            if waiting:
                await self._service.withdraw(proposal.approval_id or "")
            await self._proposals.put(
                proposal.model_copy(update={"status": SkillProposalStatus.EXPIRED})
            )
        return kept

from abc import ABC, abstractmethod

from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_batch import ApprovalBatch


class BatchPresenter(ABC):
    """Shows several pending approvals of one place as one "approve all / review
    each" (a channel with buttons). The answer comes back through
    `ApprovalAnswerHandler.approve_all`."""

    @abstractmethod
    async def present_batch(self, batch: ApprovalBatch, approvals: list[Approval]) -> None: ...

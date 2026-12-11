from datetime import datetime

from aios.cleanup.cleanup_part import CleanupPart
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_status import ApprovalStatus
from aios.storage.collection import Collection


class ApprovalCleanup(CleanupPart):
    """Deletes questions and approvals answered (or expired) before `before`; open
    ones are kept."""

    key = "approvals"

    def __init__(self, approvals: Collection[Approval]) -> None:
        self._approvals = approvals

    async def clean(self, before: datetime) -> int:
        old = self._approvals.filter(
            lambda a: (
                a.status != ApprovalStatus.PENDING and (a.answered_at or a.created_at) < before
            )
        )
        for approval in old:
            await self._approvals.delete(approval.id)
        return len(old)

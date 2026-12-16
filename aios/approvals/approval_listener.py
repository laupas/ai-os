from abc import ABC, abstractmethod

from aios.entities.approvals.approval import Approval


class ApprovalListener(ABC):
    """Acts on the answer to a detached approval (`ApprovalService.submit`), which
    no turn waits for."""

    @abstractmethod
    async def answered(self, approval: Approval) -> None:
        """Called once, after the answer is stored; ignores subjects not its own."""

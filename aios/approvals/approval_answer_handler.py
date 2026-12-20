from abc import ABC, abstractmethod

from aios.approvals.allow_request import AllowRequest
from aios.approvals.batch_outcome import BatchOutcome
from aios.entities.users.channel_account import ChannelAccount


class ApprovalAnswerHandler(ABC):
    """Receives answers to approvals, e.g. from a button a channel rendered."""

    @abstractmethod
    async def answer(
        self,
        approval_id: str,
        answer: str,
        sender: ChannelAccount,
        allow: AllowRequest | None = None,
    ) -> bool:
        """Returns False when the approval is not pending or the sender may not answer.
        `allow`: with a Yes, also allow calls like it from now on."""

    async def approve_all(self, batch_id: str, sender: ChannelAccount) -> BatchOutcome | None:
        """Answers Yes to each approval of a batch the sender may answer; None when
        there is no such batch."""
        return None

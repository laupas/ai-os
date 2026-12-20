from aios.approvals.allow_request import AllowRequest
from aios.approvals.approval_answer_handler import ApprovalAnswerHandler
from aios.approvals.batch_outcome import BatchOutcome
from aios.entities.users.channel_account import ChannelAccount


class FakeAnswers(ApprovalAnswerHandler):
    """Records the answers a channel hands on, and what "allow from now on" and
    "approve all" asked for."""

    def __init__(self, accept: bool = True) -> None:
        self.accept = accept
        self.answers: list[tuple[str, str, ChannelAccount]] = []
        self.allowed: list[AllowRequest | None] = []
        self.batches: list[tuple[str, ChannelAccount]] = []

    async def answer(
        self,
        approval_id: str,
        answer: str,
        sender: ChannelAccount,
        allow: AllowRequest | None = None,
    ) -> bool:
        self.answers.append((approval_id, answer, sender))
        self.allowed.append(allow)
        return self.accept

    async def approve_all(self, batch_id: str, sender: ChannelAccount) -> BatchOutcome | None:
        self.batches.append((batch_id, sender))
        return BatchOutcome(approved=2) if self.accept else None

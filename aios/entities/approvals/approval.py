from datetime import datetime

from pydantic import BaseModel

from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.approvals.approval_preview import ApprovalPreview
from aios.entities.approvals.approval_status import ApprovalStatus
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.permission import Permission


class Approval(BaseModel):
    """A question put to a human, with a fixed set of answers.

    A tool approval is the same thing with the options Yes and No.
    """

    id: str
    conversation_id: str
    binding: ChannelBinding
    question: str
    """The question as plain text, for every channel."""
    options: list[str]
    preview: ApprovalPreview | None = None
    """What is approved, laid out, for the channels that can show it."""
    approver_permission: Permission = Permission.APPROVE
    """The right that answers it. Some approvals may also be answered by others, as
    an `ApproverCheck` decides from `change`."""
    change: ApprovalChange | None = None
    """The configuration change it decides, when it is one."""
    voice_answerable: bool = False
    """A question an agent asked, which may be answered by speaking. Permission for a
    tool call never is: speech can be misheard, or come from someone else."""
    subject: str | None = None
    """What a detached approval decides (`ApprovalService.submit`), such as
    `skill-proposal:<id>`: nobody waits for it, an `ApprovalListener` acts on the
    answer, and it outlives a restart. None for a turn's question."""
    status: ApprovalStatus = ApprovalStatus.PENDING
    answer: str | None = None
    answered_by: str | None = None
    created_at: datetime
    answered_at: datetime | None = None

    def option_matching(self, text: str) -> str | None:
        wanted = text.strip().casefold()
        return next((o for o in self.options if o.casefold() == wanted), None)

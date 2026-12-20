from datetime import datetime

from pydantic import BaseModel

from aios.entities.approvals.approval_call import ApprovalCall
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
    """The right that answers it. `approve` (a tool question) is answered by the
    requester with `approve_own`, by whoever shares a team with them with
    `approve_team`, and by an administrator (`ApproverJudge`). Some approvals may also
    be answered by others, as an `ApproverCheck` decides from `change`."""
    requester_id: str | None = None
    """The person it is asked for: who chats, the trigger's owner in a trigger run,
    the token's owner over MCP, whoever a workflow runs for. None: only an
    administrator answers it (a visitor's chat, a skill proposal)."""
    change: ApprovalChange | None = None
    """The configuration change it decides, when it is one."""
    call: ApprovalCall | None = None
    """The tool call it asks about, when its question may become a standing rule
    ("allow from now on"); None for every question ai-os always asks."""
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
    batch_id: str | None = None
    """The "approve all" that answered it, if one did."""
    rule_id: str | None = None
    """The standing rule its answer made, if it made one."""

    def option_matching(self, text: str) -> str | None:
        wanted = text.strip().casefold()
        return next((o for o in self.options if o.casefold() == wanted), None)

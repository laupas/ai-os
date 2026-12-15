from datetime import datetime

from pydantic import BaseModel


class MailApprovalToken(BaseModel):
    """The secret in the address an approval mail was sent from
    (`approve-<token>@…`), kept only as its SHA-256 (`id`). A reply to that address
    may answer the approval, once, and only with everything else checked too
    (`MailApprovalReplies`)."""

    id: str
    approval_id: str
    address: str
    """The approver's mail address it was sent to; only a reply from it counts."""
    message_id: str
    """The approval mail's Message-ID; the reply must refer to it."""
    created_at: datetime
    used: bool = False

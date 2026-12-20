from datetime import datetime

from pydantic import BaseModel

from aios.entities.conversations.channel_binding import ChannelBinding


class ApprovalBatch(BaseModel):
    """Approvals pending together at one place, shown as one "approve all". It covers
    exactly the approvals listed when it was shown; each is still answered, checked
    and audited on its own."""

    id: str
    binding: ChannelBinding | None = None
    """Where it was shown; None for one made in the console."""
    approval_ids: list[str]
    created_at: datetime
    decided_by: str | None = None
    decided_at: datetime | None = None

from datetime import datetime

from pydantic import BaseModel

from aios.entities.mail.hold_reason import HoldReason


class HeldMail(BaseModel):
    """A mail kept back for an administrator instead of reaching an agent. Its
    message is in the data dir beside it; it is never answered."""

    id: str
    sender: str
    recipient: str = ""
    subject: str = ""
    reason: HoldReason
    detail: str = ""
    """What the check saw, e.g. `dmarc=fail`."""
    received_at: datetime

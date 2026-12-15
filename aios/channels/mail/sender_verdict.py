from pydantic import BaseModel, ConfigDict

from aios.entities.mail.hold_reason import HoldReason
from aios.entities.users.user import User


class SenderVerdict(BaseModel):
    """Whether a mail's sender is taken: their user, or why not."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    user: User | None = None
    """None with a `reason`, or for a route that takes anyone."""
    reason: HoldReason | None = None
    detail: str = ""

    @property
    def accepted(self) -> bool:
        return self.reason is None

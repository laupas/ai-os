from datetime import datetime

from pydantic import BaseModel, Field

from aios.entities.users.permission import Permission


class RightActivation(BaseModel):
    """A user's powerful rights, switched on for a while and why (like Azure PIM).
    Between `starts_at` and `ends_at` they hold the powerful rights listed here that
    their groups give them; at any other time only the rest. Ended early, `ends_at`
    moves to then, so the record stays."""

    id: str
    user_id: str
    permissions: set[Permission] = Field(default_factory=set)
    reason: str
    starts_at: datetime
    ends_at: datetime
    created_at: datetime

    def active(self, now: datetime) -> bool:
        return self.starts_at <= now < self.ends_at

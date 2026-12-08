from datetime import UTC, datetime

from pydantic import BaseModel, Field, model_validator

from aios.entities.memories.memory_kind import MemoryKind
from aios.entities.memories.memory_source import MemorySource
from aios.entities.users.user import User


class Memory(BaseModel):
    """Something a user asked ai-os to remember."""

    id: str
    user_id: str | None = None
    """The user it belongs to; None makes it shared: with `team_id`'s members, or
    without one with every user."""
    team_id: str | None = None
    """The team it is shared with; only for a memory of no user."""
    kind: MemoryKind = MemoryKind.NOTE
    subject: str | None = None
    """Who or what it is about, e.g. a person's or project's name."""
    text: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime | None = None
    """The last change; None for one never changed since it was made."""
    source: MemorySource | None = None
    """Where it was last written; None for memories older than this field."""

    def visible_to(self, user: User) -> bool:
        """Whether it goes into `user`'s turns: theirs, their team's, or everyone's."""
        if self.user_id is not None:
            return self.user_id == user.id
        return self.team_id is None or self.team_id in user.team_ids

    @model_validator(mode="after")
    def _one_owner(self) -> "Memory":
        if self.user_id is not None and self.team_id is not None:
            raise ValueError("a memory is a user's or a team's, not both: leave user_id null")
        return self

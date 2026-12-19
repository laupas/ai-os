from typing import ClassVar

from pydantic import BaseModel


class GoalActor(BaseModel):
    """Who does something to a goal, and where: for its log line."""

    AIOS: ClassVar[str] = "ai-os"

    author: str
    """A user id, or `ai-os` for a follow-up or a notice."""
    agent: str | None = None
    """The agent acting in that user's turn."""
    conversation_id: str | None = None
    """The conversation it is done from."""

    @classmethod
    def aios(cls) -> "GoalActor":
        return cls(author=cls.AIOS)

from datetime import datetime

from pydantic import BaseModel

from aios.entities.memories.memory import Memory


class ConsolidationMaterial(BaseModel):
    """What one user's pass reads, already capped and with credentials redacted."""

    memories: dict[str, Memory] = {}
    """Every memory the user's turns see, by id: what the plan may name."""
    memories_text: str = ""
    conversations_text: str = ""
    conversations: int = 0
    messages: int = 0
    truncated: bool = False
    read_until: datetime | None = None
    """The newest message read; None when there was nothing new."""

    @property
    def chars(self) -> int:
        return len(self.memories_text) + len(self.conversations_text)

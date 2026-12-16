from pydantic import BaseModel, ConfigDict, Field

from aios.entities.memories.memory_kind import MemoryKind


class ProposedMemory(BaseModel):
    """A memory the agent proposes to add."""

    model_config = ConfigDict(extra="ignore")

    kind: MemoryKind = MemoryKind.NOTE
    subject: str | None = Field(None, max_length=200)
    text: str = Field(min_length=1, max_length=4000)
    scope: str = "own"
    """`own`, `team:<id>` or `everyone`."""
    reason: str | None = Field(None, max_length=500)

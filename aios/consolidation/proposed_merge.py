from pydantic import BaseModel, ConfigDict, Field

from aios.entities.memories.memory_kind import MemoryKind


class ProposedMerge(BaseModel):
    """Memories the agent proposes to fold into the first of them; with one id, a
    correction of that memory's text."""

    model_config = ConfigDict(extra="ignore")

    ids: list[str] = Field(min_length=1, max_length=20)
    kind: MemoryKind | None = None
    subject: str | None = Field(None, max_length=200)
    text: str = Field(min_length=1, max_length=4000)
    reason: str | None = Field(None, max_length=500)

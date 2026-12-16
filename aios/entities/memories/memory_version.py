from datetime import datetime

from pydantic import BaseModel

from aios.entities.memories.memory import Memory


class MemoryVersion(BaseModel):
    """A memory as it was before a consolidation pass changed or removed it, so the
    change can be undone. Deleted after `memory_consolidation.keep_days`."""

    id: str
    memory: Memory
    pass_id: str
    change_id: str
    saved_at: datetime

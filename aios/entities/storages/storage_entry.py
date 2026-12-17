from datetime import datetime

from pydantic import BaseModel


class StorageEntry(BaseModel):
    """A file or folder in a storage, as a listing shows it."""

    path: str
    """Relative to the storage, `/`-separated."""
    name: str
    folder: bool = False
    size: int = 0
    updated_at: datetime
    updated_by: str | None = None
    agent: str | None = None
    ai_generated: bool = False
    synced_from: str | None = None
    source_url: str | None = None

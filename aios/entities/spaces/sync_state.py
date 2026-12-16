from datetime import datetime

from pydantic import BaseModel

from aios.entities.spaces.sync_result import SyncResult
from aios.entities.spaces.synced_file import SyncedFile


class SyncState(BaseModel):
    """A space's sync as it stands, runtime state beside its files
    (`.aios/sync.json`, never in the configuration repository)."""

    files: dict[str, SyncedFile] = {}
    """By path in the space."""
    source: str | None = None
    """The source url these files came from; another one starts over."""
    running: bool = False
    last_run_at: datetime | None = None
    last_user: str | None = None
    last_result: SyncResult | None = None
    error: str | None = None
    """Why the last run failed as a whole, e.g. a missing sign-in."""

from datetime import datetime

from pydantic import BaseModel


class StorageFileMeta(BaseModel):
    """What ai-os knows about a file in a storage beyond its bytes: who saved it last,
    from where, and whether an AI made it. Kept beside the files, in
    `.aios/meta/<path>.json`; a file put there on the host has none."""

    size: int
    sha256: str
    updated_at: datetime
    updated_by: str | None = None
    """The user id of whoever saved it, or for whom an agent did."""
    agent: str | None = None
    conversation_id: str | None = None
    ai_generated: bool = False
    synced_from: str | None = None
    """The connector a sync brought it through."""
    source_url: str | None = None
    """Where its master is (SharePoint, Google Drive)."""

from datetime import datetime

from pydantic import BaseModel


class StoreUpdateOutcome(BaseModel):
    """What one run of the Store check found and did, item by item (`agent:cal`)."""

    checked_at: datetime
    available: dict[str, str] = {}
    """Newer versions not installed, item to version."""
    updated: dict[str, str] = {}
    """Installed by this run, item to version."""
    skipped: dict[str, str] = {}
    """Not installed although `update` was set, item to why."""
    failed: dict[str, str] = {}
    """Installing went wrong, item to why."""
    source_errors: dict[str, str] = {}
    """Sources that could not be fetched, url to why; their last fetch was used."""

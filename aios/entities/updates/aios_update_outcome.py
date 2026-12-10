from datetime import datetime

from pydantic import BaseModel


class AiosUpdateOutcome(BaseModel):
    """One run of the ai-os update check."""

    checked_at: datetime
    current: str
    """The version running here."""
    latest: str | None = None
    """The newest version the repository offers; None when it could not be read."""
    newer: bool = False
    """Whether `latest` is newer than `current`."""
    notes: str | None = None
    """The release notes of `latest`, when it is a GitHub release."""
    url: str | None = None
    """Where to read about `latest`."""
    error: str | None = None
    """Why the newest version could not be read."""

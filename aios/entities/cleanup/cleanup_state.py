from datetime import datetime

from pydantic import BaseModel

from aios.entities.cleanup.cleanup_outcome import CleanupOutcome


class CleanupState(BaseModel):
    """What the data cleanup remembers between runs and restarts."""

    armed_at: datetime | None = None
    """When it was first found switched on; before its first run, the next run is the
    first cron slot after this, never at once."""
    last_run_at: datetime | None = None
    """When it last ran; the next run is the first cron slot after this."""
    last: CleanupOutcome | None = None

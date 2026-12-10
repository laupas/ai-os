from datetime import datetime

from pydantic import BaseModel

from aios.entities.updates.aios_update_outcome import AiosUpdateOutcome


class AiosUpdateState(BaseModel):
    """What the ai-os update check remembers between runs and restarts."""

    last_run_at: datetime | None = None
    """When it last ran; the next run is the first cron slot after this."""
    announced: str | None = None
    """The newest version the owners were told about, so it is told once."""
    last: AiosUpdateOutcome | None = None

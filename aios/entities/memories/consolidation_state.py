from datetime import datetime

from pydantic import BaseModel


class ConsolidationState(BaseModel):
    """What the consolidation schedule remembers between runs and restarts; each
    user's passes are kept on their own (`ConsolidationPass`)."""

    armed_at: datetime | None = None
    """When it was first found switched on; the first run is the first cron slot
    after this, never at once."""
    last_run_at: datetime | None = None

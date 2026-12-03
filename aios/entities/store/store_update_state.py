from datetime import datetime

from pydantic import BaseModel

from aios.entities.store.store_update_outcome import StoreUpdateOutcome


class StoreUpdateState(BaseModel):
    """What the scheduled Store check remembers between runs and restarts."""

    last_run_at: datetime | None = None
    """When it last ran, or when it was switched on; the next run is the first cron
    slot after this."""
    announced: dict[str, str] = {}
    """Updates the owners were told about, item to version, so a pending update is
    told once rather than on every run."""
    last: StoreUpdateOutcome | None = None

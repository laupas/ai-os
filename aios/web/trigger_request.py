from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class TriggerRequest(BaseModel):
    """What the console may set on a trigger. The rest (when it last fired, when it
    was made) is ai-os's to keep."""

    name: str | None = None
    """The new trigger's name, which is also its file; only when it is made (Rename
    after). Other text (`Morning brief`) is made into one (`TriggerName`)."""
    prompt: str = ""
    workflow: str | None = None
    """Starts this workflow instead of running a prompt."""
    inputs: dict[str, Any] = {}
    sync: str | None = None
    """Mirrors this storage's folder instead (administrators only)."""
    cron: list[str] = []
    once_at: datetime | None = None
    timezone: str = "Europe/Zurich"
    user_id: str
    agent: str | None = None
    team_id: str | None = None
    """A team of `user_id`'s that each run is shared with."""
    channels: list[str] | None = Field(default=None, max_length=16)
    """Chat channels each run opens on besides the console; None: the user's choice."""
    quiet: bool = False
    """Only reports when something needs attention (`Trigger.quiet`)."""
    enabled: bool = True
    max_lateness_minutes: int = Field(60, ge=1)
    webhook: bool = False
    """Whether a webhook may start it. Turned on, ai-os makes the token and shows
    it once; it is never set from here."""

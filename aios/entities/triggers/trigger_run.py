from datetime import datetime

from pydantic import BaseModel

from aios.entities.triggers.trigger_run_outcome import TriggerRunOutcome
from aios.entities.triggers.trigger_run_start import TriggerRunStart
from aios.entities.usage.token_counts import TokenCounts


class TriggerRun(BaseModel):
    """One run of a trigger, kept in the data dir (not the configuration repository)
    for the trigger's history: when, how it ended, and where to read it.

    Written when the run starts (`outcome` None while it goes) and again when it
    ends. Deleted by the cleanup (`cleanup.trigger_runs`), never with the trigger
    or its conversation, so the history says what happened even after that.
    """

    id: str
    trigger_id: str
    user_id: str
    started_by: TriggerRunStart = TriggerRunStart.SCHEDULE
    started_at: datetime
    finished_at: datetime | None = None
    outcome: TriggerRunOutcome | None = None
    """None while it runs, or when ai-os stopped before it ended."""
    conversation_id: str | None = None
    """The conversation it made, unless it stayed quiet."""
    workflow_run_id: str | None = None
    """The workflow run it started, for a trigger that starts a workflow."""
    summary: str | None = None
    """What the agent said it checked, for a quiet run."""
    error: str | None = None
    """Why it failed."""
    tokens: TokenCounts = TokenCounts()
    cost_usd: float = 0.0

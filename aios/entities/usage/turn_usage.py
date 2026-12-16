from datetime import datetime

from pydantic import BaseModel

from aios.entities.usage.turn_metrics import TurnMetrics
from aios.entities.usage.turn_outcome import TurnOutcome


class TurnUsage(BaseModel):
    """One agent turn for the statistics. No message text: who, where, what it used."""

    at: datetime
    user_id: str
    conversation_id: str
    channel: str
    trigger_id: str | None = None
    """Set when a trigger (a schedule or a webhook) started the turn."""
    workflow: str | None = None
    """Set when the turn is a step of a workflow."""
    agent: str
    """The main agent: the orchestrator, or the one the conversation was started with."""
    outcome: TurnOutcome = TurnOutcome.OK
    metrics: TurnMetrics | None = None
    """None when the turn ended before Claude reported (a timeout, a Stop)."""
    queued_seconds: float = 0.0
    """How long it waited for a free slot before it started."""
    group_ids: list[str] = []
    """The user's groups when the turn ran, for group budgets; empty in records from
    before 2.41.0, which count under the groups the user has now."""
    estimated: bool = False
    """The cost is an estimate at API prices: ai-os signed in with a subscription."""

    @property
    def total_usd(self) -> float:
        return self.metrics.total_usd if self.metrics is not None else 0.0

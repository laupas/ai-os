from pydantic import BaseModel, ConfigDict

from aios.entities.triggers.trigger_run_outcome import TriggerRunOutcome
from aios.entities.usage.turn_metrics import TurnMetrics


class TriggerRunEnd(BaseModel):
    """How one run of a trigger ended, to be recorded (`TriggerRunLog`)."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    outcome: TriggerRunOutcome
    metrics: TurnMetrics | None = None
    """What the agent's turn used."""
    conversation_id: str | None = None
    workflow_run_id: str | None = None
    summary: str | None = None
    error: str | None = None

    @classmethod
    def skipped(cls, reason: str) -> "TriggerRunEnd":
        return cls(outcome=TriggerRunOutcome.SKIPPED, error=reason)

    @classmethod
    def failed(cls, error: str, **fields: object) -> "TriggerRunEnd":
        return cls(outcome=TriggerRunOutcome.FAILED, error=error, **fields)  # type: ignore[arg-type]

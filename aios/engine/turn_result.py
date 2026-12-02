from pydantic import BaseModel

from aios.entities.usage.turn_metrics import TurnMetrics


class TurnResult(BaseModel):
    text: str
    session_id: str | None = None
    """The agent session to resume next turn."""
    metrics: TurnMetrics | None = None
    """What the turn used, for the statistics."""

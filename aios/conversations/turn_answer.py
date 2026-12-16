from pydantic import BaseModel

from aios.entities.usage.turn_metrics import TurnMetrics


class TurnAnswer(BaseModel):
    """The reply of a turn asked for by code (`TurnAsker`)."""

    conversation_id: str
    text: str
    cost_usd: float = 0.0
    metrics: TurnMetrics | None = None
    """What the turn used, as the statistics record it."""

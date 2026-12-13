from pydantic import BaseModel

from aios.entities.usage.turn_metrics import TurnMetrics


class TurnResult(BaseModel):
    text: str
    session_id: str | None = None
    """The agent session to resume next turn."""
    host: str | None = None
    """The runner it ran on; None for ai-os itself."""
    metrics: TurnMetrics | None = None
    """What the turn used, for the statistics."""

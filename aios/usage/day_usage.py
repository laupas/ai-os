from datetime import date

from pydantic import BaseModel


class DayUsage(BaseModel):
    """One day of a report, per user id."""

    day: date
    cost_usd: dict[str, float] = {}
    tokens: dict[str, int] = {}
    turns: dict[str, int] = {}
    queued_turns: int = 0
    """Turns of the day that waited for a free slot (a second or more)."""
    queued_seconds_total: float = 0.0
    queued_seconds_max: float = 0.0

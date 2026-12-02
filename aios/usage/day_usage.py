from datetime import date

from pydantic import BaseModel


class DayUsage(BaseModel):
    """One day of a report, per user id."""

    day: date
    cost_usd: dict[str, float] = {}
    tokens: dict[str, int] = {}
    turns: dict[str, int] = {}

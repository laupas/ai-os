from datetime import date
from enum import StrEnum


class BudgetPeriod(StrEnum):
    """How long a budget lasts before it starts afresh, in ai-os's time zone."""

    DAY = "day"
    MONTH = "month"

    def start_of(self, day: date) -> date:
        """The first day of the period `day` is in."""
        return day if self is BudgetPeriod.DAY else day.replace(day=1)

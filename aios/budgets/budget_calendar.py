from collections.abc import Callable
from datetime import date, datetime
from zoneinfo import ZoneInfo

from aios.common.clock import Clock


class BudgetCalendar:
    """Days as budgets count them: in ai-os's time zone as it is set now, like the
    Usage page."""

    def __init__(self, clock: Clock, timezone: Callable[[], str]) -> None:
        self._clock = clock
        self._timezone = timezone

    def today(self) -> date:
        return self.day_of(self._clock.now())

    def day_of(self, moment: datetime) -> date:
        return moment.astimezone(ZoneInfo(self._timezone())).date()

    def now(self) -> datetime:
        return self._clock.now()

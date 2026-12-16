from datetime import date, timedelta

from aios.entities.usage.turn_usage import TurnUsage
from aios.storage.append_log import AppendLog
from aios.usage.usage_sink import UsageSink

FOLDER = "usage"
# How far back a deletion looks for months to remove.
MAX_MONTHS_BACK = 240


class UsageLog(UsageSink):
    """Every turn's usage, one log per month (`<data>/usage/2026-12.jsonl`), so a
    report reads only the months it covers and old months can be deleted whole."""

    def __init__(self, log: AppendLog) -> None:
        self._log = log

    async def record(self, usage: TurnUsage) -> None:
        await self._log.append(self._name(usage.at.date()), usage.model_dump(mode="json"))

    async def read(self, start: date, end: date) -> list[TurnUsage]:
        """The turns of the months from `start` to `end`; the caller narrows to the days.

        A turn is filed by its UTC date, the caller's days are local: a day either
        side is read too, so a turn just past midnight in another month is found."""
        turns: list[TurnUsage] = []
        for month in self._months(start - timedelta(days=1), end + timedelta(days=1)):
            records = await self._log.read_all(self._name(month))
            turns.extend(TurnUsage.model_validate(r) for r in records)
        return turns

    async def delete_before(self, month: date) -> None:
        """Removes every month before the one `month` falls in."""
        first = self._shift(month.replace(day=1), -MAX_MONTHS_BACK)
        for each in self._months(first, self._shift(month.replace(day=1), -1)):
            await self._log.delete(self._name(each))

    @classmethod
    def _months(cls, start: date, end: date) -> list[date]:
        months = []
        current, last = start.replace(day=1), end.replace(day=1)
        while current <= last:
            months.append(current)
            current = cls._shift(current, 1)
        return months

    @staticmethod
    def _shift(month: date, by: int) -> date:
        index = month.year * 12 + month.month - 1 + by
        return date(index // 12, index % 12 + 1, 1)

    @staticmethod
    def _name(day: date) -> str:
        return f"{FOLDER}/{day.year:04d}-{day.month:02d}"

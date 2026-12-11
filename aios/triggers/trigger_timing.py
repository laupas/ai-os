from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from croniter import croniter

from aios.entities.triggers.trigger import Trigger


class TriggerTiming:
    """When a trigger fires next. Cron is evaluated in the trigger's own time
    zone, so "0 7 * * *" stays 07:00 local across daylight saving changes."""

    def next_after(self, trigger: Trigger, after: datetime) -> datetime | None:
        if trigger.once_at is not None:
            return trigger.once_at if trigger.last_fired_at is None else None
        zone = ZoneInfo(trigger.timezone)
        local = after.astimezone(zone)
        candidates = [croniter(expr, local).get_next(datetime) for expr in trigger.cron]
        return min(candidates) if candidates else None

    def upcoming(
        self, cron: list[str], timezone: str, after: datetime, count: int
    ) -> list[datetime]:
        """The next `count` times a schedule fires, earliest first, for a preview.
        Raises `ValueError` for a bad expression or time zone."""
        try:
            zone = ZoneInfo(timezone)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"unknown time zone: {timezone!r}") from exc
        local = after.astimezone(zone)
        times: set[datetime] = set()
        for expression in cron:
            if not croniter.is_valid(expression):
                raise ValueError(f"invalid cron expression: {expression!r}")
            runs = croniter(expression, local)
            times.update(runs.get_next(datetime) for _ in range(count))
        return sorted(times)[:count]

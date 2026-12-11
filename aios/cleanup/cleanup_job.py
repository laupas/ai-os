import asyncio
import logging
from collections.abc import Callable
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from croniter import croniter

from aios.audit.audit_trail import AuditTrail
from aios.bootstrap.background_service import BackgroundService
from aios.cleanup.cleanup_part import CleanupPart
from aios.cleanup.cleanup_state_file import CleanupStateFile
from aios.common.clock import Clock
from aios.config.cleanup_config import CleanupConfig
from aios.entities.audit.audit_action import AuditAction
from aios.entities.cleanup.cleanup_outcome import CleanupOutcome
from aios.entities.cleanup.cleanup_state import CleanupState

log = logging.getLogger(__name__)

AREA = "cleanup"


class CleanupJob(BackgroundService):
    """Deletes old data on the cron times of `cleanup` in aios.yaml: each part whose
    kind has a number of days there, in the order of the parts. A part that fails
    leaves the others to run. Every part that deleted something is recorded in the
    audit trail.

    The section is read on every tick, so it applies without a restart. Switched on,
    it waits for the next cron slot, never runs at once; after a run, the next slot
    after it.
    """

    def __init__(
        self,
        parts: list[CleanupPart],
        state: CleanupStateFile,
        trail: AuditTrail,
        clock: Clock,
        config: Callable[[], CleanupConfig],
        timezone: Callable[[], str],
        tick_seconds: float = 60,
    ) -> None:
        self._parts = list(parts)
        self._state = state
        self._trail = trail
        self._clock = clock
        self._config = config
        self._timezone = timezone
        self._tick_seconds = tick_seconds
        self._lock = asyncio.Lock()

    async def run(self) -> None:
        while True:
            try:
                await self.tick()
            except Exception:
                log.exception("cleanup: tick failed")
            await asyncio.sleep(self._tick_seconds)

    async def tick(self) -> None:
        config = self._config()
        if not config.enabled:
            return
        state = self._state.read()
        if state.last_run_at is None and state.armed_at is None:
            self._state.write(state.model_copy(update={"armed_at": self._clock.now()}))
            return
        if self.next_run(config, state) <= self._clock.now():
            await self.run_now()

    def next_run(self, config: CleanupConfig, state: CleanupState) -> datetime:
        after = (state.last_run_at or state.armed_at or self._clock.now()).astimezone(
            ZoneInfo(self._timezone())
        )
        return min(croniter(expr, after).get_next(datetime) for expr in config.cron)

    def status(self) -> dict:
        """For the console: what is kept how long, when it runs next, what it last did."""
        config = self._config()
        state = self._state.read()
        upcoming = (
            self.next_run(config, state)
            if config.enabled and (state.last_run_at or state.armed_at)
            else None
        )
        return {
            "enabled": config.enabled,
            "days": {part.key: config.days(part.key) for part in self._parts},
            "last_run_at": state.last_run_at.isoformat() if state.last_run_at else None,
            "next_run_at": upcoming.isoformat() if upcoming else None,
            "last": state.last.model_dump(mode="json") if state.last else None,
        }

    async def run_now(self) -> CleanupOutcome:
        """One run, on time or from Run now: one at a time, never two at once."""
        async with self._lock:
            config = self._config()
            now = self._clock.now()
            outcome = CleanupOutcome(ran_at=now)
            for part in self._parts:
                days = config.days(part.key)
                if days is None:
                    continue
                try:
                    removed = await part.clean(now - timedelta(days=days))
                except Exception as exc:
                    log.exception("cleanup: %s failed", part.key)
                    outcome.errors[part.key] = str(exc) or type(exc).__name__
                    continue
                outcome.removed[part.key] = removed
                if removed != 0:
                    detail = f"older than {days} days" + (
                        f": {removed} deleted" if removed is not None else ""
                    )
                    await self._trail.record(AREA, part.key, AuditAction.DELETED, detail=detail)
            state = self._state.read()
            self._state.write(state.model_copy(update={"last_run_at": now, "last": outcome}))
        log.info(
            "cleanup: %s%s",
            ", ".join(f"{k} {'done' if v is None else v}" for k, v in outcome.removed.items())
            or "nothing to clean",
            f" (failed: {', '.join(outcome.errors)})" if outcome.errors else "",
        )
        return outcome

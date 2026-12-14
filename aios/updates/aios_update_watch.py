import asyncio
import logging
from collections.abc import Callable
from datetime import datetime
from zoneinfo import ZoneInfo

from croniter import croniter

from aios.bootstrap.background_service import BackgroundService
from aios.common.clock import Clock
from aios.config.aios_updates_config import AiosUpdatesConfig
from aios.config.icons_config import IconsConfig
from aios.entities.updates.aios_update_outcome import AiosUpdateOutcome
from aios.entities.updates.aios_update_state import AiosUpdateState
from aios.store.store_update_notifier import StoreUpdateNotifier
from aios.store.store_version import StoreVersion
from aios.updates.aios_update_state_file import AiosUpdateStateFile
from aios.updates.release_source import ReleaseSource
from aios.updates.release_source_error import ReleaseSourceError

log = logging.getLogger(__name__)

NOTES_LIMIT = 1500
"""Release notes longer than this are cut in the message; the link has them all."""


class AiosUpdateWatch(BackgroundService):
    """Asks the repository in `aios_updates` for its newest version on the cron times
    there, and tells the owners once per version when it is newer than the one running.
    It never updates: ai-os cannot replace its own container; `hint` says how this
    installation is updated.

    The section is read on every tick, so it applies without a restart. The very first
    run is at once, so a new installation knows where it stands; after that, the next
    cron slot, never one in the past.
    """

    def __init__(
        self,
        source: ReleaseSource,
        notifier: StoreUpdateNotifier,
        state: AiosUpdateStateFile,
        clock: Clock,
        config: Callable[[], AiosUpdatesConfig],
        timezone: Callable[[], str],
        current: str,
        tick_seconds: float = 60,
        icons: Callable[[], IconsConfig] = IconsConfig,
    ) -> None:
        self._source = source
        self._notifier = notifier
        self._state = state
        self._clock = clock
        self._config = config
        self._timezone = timezone
        self._icons = icons
        self._current = current
        self._tick_seconds = tick_seconds
        self._lock = asyncio.Lock()

    async def run(self) -> None:
        while True:
            try:
                await self.tick()
            except Exception:
                log.exception("ai-os updates: tick failed")
            await asyncio.sleep(self._tick_seconds)

    async def tick(self) -> None:
        config = self._config()
        state = self._state.read()
        if not config.enabled:
            return
        if state.last_run_at is None or self.next_run(config, state) <= self._clock.now():
            await self.check_now()

    def next_run(self, config: AiosUpdatesConfig, state: AiosUpdateState) -> datetime:
        after = (state.last_run_at or self._clock.now()).astimezone(ZoneInfo(self._timezone()))
        return min(croniter(expr, after).get_next(datetime) for expr in config.cron)

    def status(self) -> dict:
        """For the console: the section's effect, when it runs next, what it last found."""
        config = self._config()
        state = self._state.read()
        upcoming = self.next_run(config, state) if config.enabled and state.last_run_at else None
        last = state.last
        # A check from before this version was deployed may still call it newer.
        if last is not None and last.latest is not None:
            last = last.model_copy(
                update={
                    "current": self._current,
                    "newer": StoreVersion.newer(last.latest, self._current),
                }
            )
        return {
            "enabled": config.enabled,
            "repo": config.repo,
            "hint": config.hint,
            "current": self._current,
            "last_run_at": state.last_run_at.isoformat() if state.last_run_at else None,
            "next_run_at": upcoming.isoformat() if upcoming else None,
            "last": last.model_dump(mode="json") if last else None,
        }

    async def check_now(self) -> AiosUpdateOutcome:
        """One run, on time or from Check now: one at a time, never two at once."""
        async with self._lock:
            config = self._config()
            outcome = AiosUpdateOutcome(checked_at=self._clock.now(), current=self._current)
            try:
                latest = await self._source.latest(config.repo)
            except ReleaseSourceError as exc:
                outcome.error = str(exc)
            except Exception as exc:
                log.exception("ai-os updates: reading %s failed", config.repo)
                outcome.error = str(exc) or type(exc).__name__
            else:
                outcome.latest = latest.version
                outcome.notes = latest.notes
                outcome.url = latest.url
                outcome.newer = StoreVersion.newer(latest.version, self._current)
            announced = self._state.read().announced
            tell = outcome.newer and outcome.latest != announced
            self._state.write(
                AiosUpdateState(
                    last_run_at=outcome.checked_at,
                    announced=outcome.latest if tell else announced,
                    last=outcome,
                )
            )
        if tell:
            await self._notifier.notify(self._text(outcome, config.hint, self._icons()))
        log.info(
            "ai-os updates: running %s, newest %s%s",
            outcome.current,
            outcome.latest or "unknown",
            f" ({outcome.error})" if outcome.error else "",
        )
        return outcome

    @staticmethod
    def _text(outcome: AiosUpdateOutcome, hint: str, icons: IconsConfig) -> str:
        lines = [
            f"{icons.mark('update_available')}ai-os {outcome.latest} is available "
            f"(this one runs {outcome.current})."
        ]
        if outcome.notes:
            notes = outcome.notes
            if len(notes) > NOTES_LIMIT:
                notes = notes[:NOTES_LIMIT].rsplit("\n", 1)[0] + "\n…"
            lines.append(notes)
        if outcome.url:
            lines.append(outcome.url)
        if hint.strip():
            lines.append(f"To update: {hint.strip()}")
        return "\n".join(lines)

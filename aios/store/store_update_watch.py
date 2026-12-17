import asyncio
import logging
from collections.abc import Callable
from datetime import datetime
from zoneinfo import ZoneInfo

from croniter import croniter

from aios.bootstrap.background_service import BackgroundService
from aios.common.clock import Clock
from aios.config.icons_config import IconsConfig
from aios.config.store_update_mode import StoreUpdateMode
from aios.config.store_updates_config import StoreUpdatesConfig
from aios.entities.store.store_update_outcome import StoreUpdateOutcome
from aios.entities.store.store_update_state import StoreUpdateState
from aios.entities.users.user import User
from aios.store.store_error import StoreError
from aios.store.store_sources import StoreSources
from aios.store.store_update import StoreUpdate
from aios.store.store_update_check import StoreUpdateCheck
from aios.store.store_update_notifier import StoreUpdateNotifier
from aios.store.store_update_state_file import StoreUpdateStateFile
from aios.store.store_updater import StoreUpdater
from aios.variables.variable_field_state import VariableFieldState

log = logging.getLogger(__name__)

AIOS = User(id="ai-os", name="ai-os")
"""Who an automatic update is recorded as installed by."""


class StoreUpdateWatch(BackgroundService):
    """Fetches the Store's sources on the cron times in `store_updates` and tells the
    owners about newer versions of what was installed from them; with `mode: update`
    it installs them first, through the same `StoreUpdater` as the console's Update.

    What an automatic update leaves alone, and says why: a code connector unless
    `include_code` (a program that runs on this server), and an item whose new
    version asks for a variable that has no value yet. A pending update is told
    once per version, not on every run. The section is read on every tick, so it
    applies without a restart; switched on, the first run is the next cron slot,
    never one in the past.
    """

    def __init__(
        self,
        sources: StoreSources,
        check: StoreUpdateCheck,
        updater: StoreUpdater,
        fields: VariableFieldState,
        notifier: StoreUpdateNotifier,
        state: StoreUpdateStateFile,
        clock: Clock,
        config: Callable[[], StoreUpdatesConfig],
        timezone: Callable[[], str],
        tick_seconds: float = 60,
        icons: Callable[[], IconsConfig] = IconsConfig,
    ) -> None:
        self._sources = sources
        self._check = check
        self._updater = updater
        self._fields = fields
        self._notifier = notifier
        self._state = state
        self._clock = clock
        self._config = config
        self._timezone = timezone
        self._icons = icons
        self._tick_seconds = tick_seconds
        self._lock = asyncio.Lock()

    async def run(self) -> None:
        while True:
            try:
                await self.tick()
            except Exception:
                log.exception("store updates: tick failed")
            await asyncio.sleep(self._tick_seconds)

    async def tick(self) -> None:
        config = self._config()
        state = self._state.read()
        if not config.enabled:
            if state.last_run_at is not None:  # switched on again, it waits for a slot
                self._state.write(state.model_copy(update={"last_run_at": None}))
            return
        now = self._clock.now()
        if state.last_run_at is None:
            self._state.write(state.model_copy(update={"last_run_at": now}))
            return
        if self.next_run(config, state) <= now:
            await self.check_now()

    def next_run(self, config: StoreUpdatesConfig, state: StoreUpdateState) -> datetime:
        after = (state.last_run_at or self._clock.now()).astimezone(ZoneInfo(self._timezone()))
        return min(croniter(expr, after).get_next(datetime) for expr in config.cron)

    def status(self) -> dict:
        """For the Store page: the section's effect, when it runs next, what it last did."""
        config = self._config()
        state = self._state.read()
        upcoming = self.next_run(config, state) if config.enabled else None
        return {
            "enabled": config.enabled,
            "mode": config.mode.value,
            "include_code": config.include_code,
            "last_run_at": state.last_run_at.isoformat() if state.last_run_at else None,
            "next_run_at": upcoming.isoformat() if upcoming else None,
            "last": state.last.model_dump(mode="json") if state.last else None,
        }

    async def check_now(self) -> StoreUpdateOutcome:
        """One run, on time or from Check now: one at a time, never two at once."""
        async with self._lock:
            config = self._config()
            listings = await self._sources.listings(refresh=True)
            outcome = StoreUpdateOutcome(
                checked_at=self._clock.now(),
                source_errors={s.url: s.error for s in listings if s.error},
            )
            for update in self._check.available(listings):
                key = str(update.ref)
                if config.mode is StoreUpdateMode.UPDATE:
                    await self._install(update, config, outcome)
                else:
                    outcome.available[key] = update.latest
            # What is still pending after this run; told again only in a newer version.
            pending = {str(u.ref): u.latest for u in self._check.available(listings)}
            announced = self._state.read().announced
            news = {k for k, v in pending.items() if announced.get(k) != v}
            text = self._text(outcome, news, self._icons())
            self._state.write(
                StoreUpdateState(last_run_at=outcome.checked_at, announced=pending, last=outcome)
            )
        if text:
            await self._notifier.notify(text)
        log.info(
            "store updates: %d available, %d updated, %d skipped, %d failed",
            len(outcome.available),
            len(outcome.updated),
            len(outcome.skipped),
            len(outcome.failed),
        )
        return outcome

    async def _install(
        self, update: StoreUpdate, config: StoreUpdatesConfig, outcome: StoreUpdateOutcome
    ) -> None:
        key = str(update.ref)
        try:
            plan = await self._updater.plan(update.ref)
            if plan.runs_program and not config.include_code:
                what = "a code connector" if plan.code else "runs a program on this server"
                outcome.skipped[key] = f"{what}: update it on the Store page"
                return
            missing = self._fields.missing(plan.variables)
            if missing:
                outcome.skipped[key] = f"needs a value for {', '.join(missing)}"
                return
            if plan.conflicts:
                changed = ", ".join(plan.conflicts)
                outcome.skipped[key] = f"changed here too ({changed}): update it on the Store page"
                return
            result = await self._updater.apply(plan, AIOS, trust_code=config.include_code)
            outcome.updated[key] = result.version or update.latest
        except StoreError as exc:
            outcome.failed[key] = str(exc)
        except Exception as exc:  # one item must not stop the others
            log.exception("store updates: updating %s failed", key)
            outcome.failed[key] = str(exc) or type(exc).__name__

    @staticmethod
    def _text(outcome: StoreUpdateOutcome, news: set[str], icons: IconsConfig) -> str:
        """Empty when there is nothing the owners have not been told."""
        lines = []
        if outcome.updated:
            lines.append(f"{icons.mark('store_updated')}Store: updated automatically")
            lines += [f"• {k} → {v}" for k, v in outcome.updated.items()]
        if outcome.failed:
            lines.append(f"{icons.mark('store_failed')}Store: these updates failed")
            lines += [f"• {k}: {why}" for k, why in outcome.failed.items()]
        available = {k: v for k, v in outcome.available.items() if k in news}
        if available:
            lines.append(f"{icons.mark('store_available')}Store: newer versions are available")
            lines += [f"• {k} → {v}" for k, v in available.items()]
        skipped = {k: v for k, v in outcome.skipped.items() if k in news}
        if skipped:
            lines.append(f"{icons.mark('store_available')}Store: not updated automatically")
            lines += [f"• {k}: {why}" for k, why in skipped.items()]
        if available or skipped:
            lines.append("Update them on the Store page of the console.")
        return "\n".join(lines)

import asyncio
import logging
from collections.abc import Callable
from datetime import timedelta

from aios.bootstrap.background_service import BackgroundService
from aios.common.clock import Clock
from aios.config.triggers_config import TriggersConfig
from aios.entities.triggers.trigger import Trigger
from aios.storage.collection import Collection
from aios.triggers.follow_up_source import FollowUpSource
from aios.triggers.trigger_runner import TriggerRunner
from aios.triggers.trigger_timing import TriggerTiming

log = logging.getLogger(__name__)


class TriggerLoop(BackgroundService):
    """Checks the triggers every tick and starts the due ones, each in its own task.

    A trigger seen for the first time is only stamped, so it fires from its next
    slot on rather than for a slot in the past. A slot missed by more than
    `max_lateness_minutes` (e.g. the host was down) is skipped, not replayed.

    `triggers` in aios.yaml is read on every tick: switched off, nothing fires
    until it is switched on again, without a restart.

    A trigger whose last run is still going (or still waiting for a slot) skips
    its slot instead of piling up runs behind it.

    `sources` add runs that have no trigger file (a goal's follow-up): the same tick
    starts them through the same runner, so they are recorded, budgeted and quiet
    the same way, and there is no second scheduler. One still going is left until
    it ended, and taken (`FollowUpSource.taken`) only then.
    """

    def __init__(
        self,
        triggers: Collection[Trigger],
        timing: TriggerTiming,
        runner: TriggerRunner,
        clock: Clock,
        config: Callable[[], TriggersConfig],
        sources: list[FollowUpSource] | None = None,
    ) -> None:
        self._triggers = triggers
        self._timing = timing
        self._runner = runner
        self._clock = clock
        self._config = config
        self._sources = sources or []
        self._tasks: dict[str, asyncio.Task[None]] = {}

    async def run(self) -> None:
        log.info("triggers running, %d triggers", len(self._triggers.all()))
        while True:
            config = self._config()
            if config.enabled:
                try:
                    await self.tick()
                except Exception:
                    log.exception("triggers tick failed")
            await asyncio.sleep(config.tick_seconds)

    async def tick(self) -> None:
        now = self._clock.now()
        for trigger in self._triggers.filter(lambda s: s.enabled):
            if trigger.cron and trigger.last_fired_at is None:
                await self._triggers.put(trigger.model_copy(update={"last_fired_at": now}))
                continue
            due = self._timing.next_after(trigger, trigger.last_fired_at or now)
            if due is None or due > now:
                continue
            if now - due > timedelta(minutes=trigger.max_lateness_minutes):
                log.warning("trigger %s: skipping the run due at %s", trigger.id, due)
                await self._mark_fired(trigger, now)
                continue
            await self._mark_fired(trigger, now)
            if trigger.id in self._tasks:
                log.warning(
                    "trigger %s: its last run is still going; skipping this one", trigger.id
                )
                continue
            self._start(trigger)
        for source in self._sources:
            await self._follow_up(source, now)

    async def _follow_up(self, source: FollowUpSource, now) -> None:  # type: ignore[no-untyped-def]
        try:
            due = await source.due(now)
        except Exception:
            log.exception("follow-ups of %s failed", type(source).__name__)
            return
        for trigger in due:
            if trigger.id in self._tasks:
                continue
            if await source.taken(trigger, now):
                self._start(trigger, source)

    async def _mark_fired(self, trigger: Trigger, now) -> None:  # type: ignore[no-untyped-def]
        if trigger.once_at is not None:
            await self._triggers.delete(trigger.id)
        else:
            await self._triggers.put(trigger.model_copy(update={"last_fired_at": now}))

    def _start(self, trigger: Trigger, source: FollowUpSource | None = None) -> None:
        log.info("trigger %s firing", trigger.id)
        task = asyncio.create_task(self._run(trigger, source))
        self._tasks[trigger.id] = task
        task.add_done_callback(lambda _: self._tasks.pop(trigger.id, None))

    async def _run(self, trigger: Trigger, source: FollowUpSource | None) -> None:
        await self._runner.run(trigger)
        if source is not None:
            try:
                await source.finished(trigger)
            except Exception:
                log.exception("trigger %s: after the run", trigger.id)

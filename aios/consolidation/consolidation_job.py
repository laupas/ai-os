import asyncio
import logging
from collections.abc import Callable
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from croniter import croniter

from aios.bootstrap.background_service import BackgroundService
from aios.common.clock import Clock
from aios.config.memory_consolidation_config import MemoryConsolidationConfig
from aios.consolidation.consolidation_retention import ConsolidationRetention
from aios.consolidation.consolidation_state_file import ConsolidationStateFile
from aios.consolidation.consolidation_turn import ConsolidationTurn
from aios.consolidation.user_consolidation import UserConsolidation
from aios.entities.memories.consolidation_pass import ConsolidationPass
from aios.entities.memories.consolidation_state import ConsolidationState
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.users.authorizer import Authorizer

log = logging.getLogger(__name__)

GUEST_CHANNEL = "embed"
"""The account an anonymous embedded chat's guest user writes from: many visitors
share it, so there is no one person whose memories a pass could tidy."""


class ConsolidationJob(BackgroundService):
    """Runs a memory consolidation pass for every user who may chat, one after the
    other, on the cron times of `memory_consolidation` in aios.yaml; then drops what
    is older than `keep_days`. Off by default.

    The section is read on every tick, so it applies without a restart. Switched on,
    it waits for the next cron slot, never runs at once; Run now runs it whatever
    the schedule says."""

    def __init__(
        self,
        users: Collection[User],
        authorizer: Authorizer,
        consolidation: UserConsolidation,
        turn: ConsolidationTurn,
        retention: ConsolidationRetention,
        state: ConsolidationStateFile,
        clock: Clock,
        config: Callable[[], MemoryConsolidationConfig],
        timezone: Callable[[], str],
        tick_seconds: float = 60,
    ) -> None:
        self._users = users
        self._authorizer = authorizer
        self._consolidation = consolidation
        self._turn = turn
        self._retention = retention
        self._state = state
        self._clock = clock
        self._config = config
        self._timezone = timezone
        self._tick_seconds = tick_seconds
        self._lock = asyncio.Lock()
        self._task: asyncio.Task | None = None

    async def run(self) -> None:
        while True:
            try:
                await self.tick()
            except Exception:
                log.exception("memory consolidation: tick failed")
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

    def next_run(self, config: MemoryConsolidationConfig, state: ConsolidationState) -> datetime:
        after = (state.last_run_at or state.armed_at or self._clock.now()).astimezone(
            ZoneInfo(self._timezone())
        )
        return min(croniter(expr, after).get_next(datetime) for expr in config.cron)

    def eligible(self) -> list[User]:
        """Everyone who may chat, except an embedded chat's shared guest."""
        return [
            u
            for u in self._users.all()
            if self._authorizer.has(u, Permission.CHAT) and u.account_for(GUEST_CHANNEL) is None
        ]

    def running(self) -> bool:
        return self._lock.locked()

    def start_now(self) -> bool:
        """Run now without waiting for it (a run talks to Claude once per user, which
        takes longer than a request should); False when one is running already."""
        if self.running() or (self._task is not None and not self._task.done()):
            return False
        self._task = asyncio.create_task(self.run_now())
        return True

    async def run_now(self, user_ids: list[str] | None = None) -> list[ConsolidationPass]:
        """One run, on time or from Run now: one at a time, never two at once. With
        `user_ids`, only those users (still only those who may chat)."""
        async with self._lock:
            config = self._config()
            now = self._clock.now()
            await self._retention.prune(now - timedelta(days=config.keep_days))
            await self._turn.sweep()
            runs = []
            for user in self.eligible():
                if user_ids is not None and user.id not in user_ids:
                    continue
                try:
                    runs.append(await self._consolidation.run(user, config))
                except Exception:
                    log.exception("memory consolidation: the pass of %s failed", user.id)
            state = self._state.read()
            self._state.write(state.model_copy(update={"last_run_at": now}))
        log.info(
            "memory consolidation: %d passes, %d with changes",
            len(runs),
            sum(1 for r in runs if r.changes),
        )
        return runs

    def status(self) -> dict:
        """For the console: whether it is on, when it runs next, and each user's last pass."""
        config = self._config()
        state = self._state.read()
        upcoming = (
            self.next_run(config, state)
            if config.enabled and (state.last_run_at or state.armed_at)
            else None
        )
        users = []
        for user in self.eligible():
            last = self._consolidation.latest(user.id)
            users.append(
                {
                    "user_id": user.id,
                    "name": user.name,
                    "auto_apply": user.memory_auto_apply,
                    "last": last.model_dump(mode="json", exclude={"changes"}) if last else None,
                    "changes": self._counts(last) if last else {},
                }
            )
        return {
            "enabled": config.enabled,
            "running": self.running(),
            "last_run_at": state.last_run_at.isoformat() if state.last_run_at else None,
            "next_run_at": upcoming.isoformat() if upcoming else None,
            "users": users,
        }

    @staticmethod
    def _counts(run: ConsolidationPass) -> dict[str, int]:
        counts: dict[str, int] = {}
        for change in run.changes:
            counts[change.status.value] = counts.get(change.status.value, 0) + 1
        return counts

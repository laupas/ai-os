import asyncio
from collections.abc import Awaitable, Callable

from aios.entities.agents.agent import Agent
from aios.entities.runners.runner import Runner
from aios.entities.users.user import User
from aios.runners.no_runner_error import NoRunnerError
from aios.runners.runner_link import RunnerLink
from aios.runners.runner_registry import RunnerRegistry
from aios.runners.runners_busy_error import RunnersBusyError
from aios.storage.collection import Collection
from aios.users.audience import Audience


class RunnerSelector:
    """Finds the runner an agent runs on for a user: switched on, connected, with
    every label the agent names, open to the user (its owner, or for a shared one
    `available_to`), and with room. Of those, the least busy.

    `acquire` waits up to `wait_seconds()` while every fitting runner is busy, and
    takes the place on the chosen one at once."""

    POLL_SECONDS = 1.0

    def __init__(
        self,
        runners: Collection[Runner],
        registry: RunnerRegistry,
        audience: Audience,
        wait_seconds: Callable[[], float] = lambda: 0,
    ) -> None:
        self._runners = runners
        self._registry = registry
        self._audience = audience
        self._wait_seconds = wait_seconds
        self._waiting = 0

    def waiting(self) -> int:
        """Turns waiting for a runner right now."""
        return self._waiting

    async def acquire(
        self,
        agent: Agent,
        user: User,
        run_id: str,
        on_wait: Callable[[str], Awaitable[None]] | None = None,
    ) -> tuple[Runner, RunnerLink]:
        """Like `select`, waiting while the fitting runners are busy; the place is
        reserved for `run_id` until the caller releases it on the link."""
        loop = asyncio.get_running_loop()
        give_up = loop.time() + self._wait_seconds()
        told = False
        self._waiting += 1
        try:
            while True:
                try:
                    runner, link = self.select(agent, user)
                except RunnersBusyError as exc:
                    if loop.time() >= give_up:
                        raise
                    if on_wait is not None and not told:
                        told = True
                        await on_wait(str(exc))
                    await asyncio.sleep(self.POLL_SECONDS)
                    continue
                link.reserve(run_id)
                return runner, link
        finally:
            self._waiting -= 1

    def usable_by(self, runner: Runner, user: User) -> bool:
        if runner.owner_id is not None:
            return runner.owner_id == user.id
        return self._audience.includes(user, runner.available_to)

    def select(self, agent: Agent, user: User) -> tuple[Runner, RunnerLink]:
        wanted = set(agent.runs_on)
        fitting = [
            r
            for r in self._runners.all()
            if r.enabled and wanted <= r.all_labels() and self.usable_by(r, user)
        ]
        labels = ", ".join(sorted(wanted))
        if not fitting:
            raise NoRunnerError(f"no runner with the labels {labels} is set up for {user.name}")
        connected = [
            (r, link)
            for r in fitting
            if (link := self._registry.link(r.id)) is not None and not link.closed
        ]
        if not connected:
            names = ", ".join(sorted(r.id for r in fitting))
            raise NoRunnerError(
                f"{agent.name} runs on a runner with the labels {labels}, and none is "
                f"connected right now ({names})"
            )
        free = [(r, link) for r, link in connected if link.active < r.max_parallel]
        if not free:
            raise RunnersBusyError(f"every runner for {agent.name} is busy; try again shortly")
        return min(free, key=lambda pair: pair[1].active / max(pair[0].max_parallel, 1))

from aios.entities.agents.agent import Agent
from aios.entities.runners.runner import Runner
from aios.entities.users.user import User
from aios.runners.no_runner_error import NoRunnerError
from aios.runners.runner_link import RunnerLink
from aios.runners.runner_registry import RunnerRegistry
from aios.storage.collection import Collection
from aios.users.audience import Audience


class RunnerSelector:
    """Finds the runner an agent runs on for a user: switched on, connected, with
    every label the agent names, open to the user (its owner, or for a shared one
    `available_to`), and with room. Of those, the least busy."""

    def __init__(
        self, runners: Collection[Runner], registry: RunnerRegistry, audience: Audience
    ) -> None:
        self._runners = runners
        self._registry = registry
        self._audience = audience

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
            raise NoRunnerError(f"every runner for {agent.name} is busy; try again shortly")
        return min(free, key=lambda pair: pair[1].active / max(pair[0].max_parallel, 1))

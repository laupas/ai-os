import asyncio
from collections.abc import Callable

from aios.admission.container_resources import ContainerResources
from aios.admission.load_report import LoadReport
from aios.admission.runner_load import RunnerLoad
from aios.admission.turn_admission import TurnAdmission
from aios.entities.runners.runner import Runner
from aios.runners.runner_registry import RunnerRegistry
from aios.runners.runner_selector import RunnerSelector
from aios.storage.collection import Collection


class LoadBoard:
    """The load view: turns running and waiting here, each runner's runs, and the
    container's memory. Only reads."""

    def __init__(
        self,
        admission: TurnAdmission,
        runners: Collection[Runner],
        registry: RunnerRegistry,
        selector: RunnerSelector | None = None,
        resources: Callable[[], ContainerResources] = ContainerResources.read,
    ) -> None:
        self._selector = selector
        self._admission = admission
        self._runners = runners
        self._registry = registry
        self._resources = resources

    async def report(self) -> LoadReport:
        return LoadReport(
            turns=self._admission.snapshot(),
            runners=[self._runner(r) for r in sorted(self._runners.all(), key=lambda r: r.id)],
            runner_waiting=self._selector.waiting() if self._selector is not None else 0,
            resources=await asyncio.to_thread(self._resources),
        )

    def _runner(self, runner: Runner) -> RunnerLoad:
        link = self._registry.link(runner.id)
        connected = link is not None and not link.closed
        return RunnerLoad(
            id=runner.id,
            connected=connected,
            active=link.active if link is not None and connected else 0,
            max_parallel=runner.max_parallel,
        )

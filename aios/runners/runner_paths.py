from aios.approvals.host_paths import HostPaths
from aios.runners.runner_link import RunnerLink


class RunnerPaths(HostPaths):
    """Paths resolved on the runner a run is on."""

    def __init__(self, link: RunnerLink, run_id: str) -> None:
        self._link = link
        self._run_id = run_id

    async def resolve(self, paths: list[str]) -> list[str]:
        return await self._link.resolve(self._run_id, paths)

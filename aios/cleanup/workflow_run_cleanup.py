from datetime import datetime

from aios.cleanup.cleanup_part import CleanupPart
from aios.entities.workflows.workflow_run import WorkflowRun
from aios.storage.collection import Collection


class WorkflowRunCleanup(CleanupPart):
    """Deletes workflow runs that finished before `before`; running and waiting ones
    are kept, whatever their age."""

    key = "workflow_runs"

    def __init__(self, runs: Collection[WorkflowRun]) -> None:
        self._runs = runs

    async def clean(self, before: datetime) -> int:
        old = self._runs.filter(
            lambda r: r.status.finished and (r.finished_at or r.updated_at) < before
        )
        for run in old:
            await self._runs.delete(run.id)
        return len(old)

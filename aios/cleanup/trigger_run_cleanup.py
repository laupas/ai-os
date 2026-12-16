from datetime import datetime

from aios.cleanup.cleanup_part import CleanupPart
from aios.entities.triggers.trigger_run import TriggerRun
from aios.storage.collection import Collection


class TriggerRunCleanup(CleanupPart):
    """Deletes the records of trigger runs that ended (or, cut short by a restart,
    started) before `before`. The conversations they made are the conversations'
    cleanup's."""

    key = "trigger_runs"

    def __init__(self, runs: Collection[TriggerRun]) -> None:
        self._runs = runs

    async def clean(self, before: datetime) -> int:
        old = self._runs.filter(lambda r: (r.finished_at or r.started_at) < before)
        for run in old:
            await self._runs.delete(run.id)
        return len(old)

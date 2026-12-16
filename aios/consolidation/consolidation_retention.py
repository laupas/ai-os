from datetime import datetime

from aios.entities.memories.consolidation_pass import ConsolidationPass
from aios.entities.memories.consolidation_status import ConsolidationStatus
from aios.entities.memories.memory_version import MemoryVersion
from aios.storage.collection import Collection


class ConsolidationRetention:
    """What a pass keeps only for `keep_days`: the previous versions of what it
    changed (after that, the change cannot be undone), its changes still waiting for
    a decision (they expire), and its record, except each user's latest, which says
    where their next pass starts reading."""

    def __init__(
        self, passes: Collection[ConsolidationPass], versions: Collection[MemoryVersion]
    ) -> None:
        self._passes = passes
        self._versions = versions

    async def prune(self, before: datetime) -> None:
        for version in self._versions.filter(lambda v: v.saved_at < before):
            await self._versions.delete(version.id)
        latest = self._latest()
        for run in self._passes.filter(lambda p: p.started_at < before):
            if run.id not in latest:
                await self._passes.delete(run.id)
                continue
            expired = [
                c.model_copy(update={"status": ConsolidationStatus.EXPIRED})
                for c in run.changes
                if c.status is ConsolidationStatus.PENDING
            ]
            for change in expired:
                run = run.with_change(change)
            if expired:
                await self._passes.put(run)

    def _latest(self) -> set[str]:
        newest: dict[str, ConsolidationPass] = {}
        for run in self._passes.all():
            known = newest.get(run.user_id)
            if known is None or run.started_at > known.started_at:
                newest[run.user_id] = run
        return {run.id for run in newest.values()}

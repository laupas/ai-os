from aios.entities.triggers.trigger_run import TriggerRun
from aios.renames.rename_kind import RenameKind
from aios.renames.rename_part import RenamePart
from aios.storage.collection import Collection


class TriggerRunReferences(RenamePart):
    """A trigger's runs are found by its name: they go with it, so its history stays."""

    def __init__(self, runs: Collection[TriggerRun]) -> None:
        self._runs = runs

    def _using(self, kind: RenameKind, old: str) -> list[TriggerRun]:
        if kind is not RenameKind.TRIGGER:
            return []
        return [r for r in self._runs.all() if r.trigger_id == old]

    def uses(self, kind: RenameKind, old: str) -> list[str]:
        count = len(self._using(kind, old))
        return [f"{count} run{'s' if count > 1 else ''}"] if count else []

    async def apply(self, kind: RenameKind, old: str, new: str) -> None:
        for run in self._using(kind, old):
            await self._runs.put(run.model_copy(update={"trigger_id": new}))

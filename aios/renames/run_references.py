from aios.entities.workflows.workflow_run import WorkflowRun
from aios.renames.rename_kind import RenameKind
from aios.renames.rename_part import RenamePart
from aios.storage.collection import Collection


class RunReferences(RenamePart):
    """A workflow's runs are found by its name: they go with it, so its history
    stays. What a run did (its steps and their agents) is left as it happened."""

    def __init__(self, runs: Collection[WorkflowRun]) -> None:
        self._runs = runs

    def _using(self, kind: RenameKind, old: str) -> list[WorkflowRun]:
        if kind is not RenameKind.WORKFLOW:
            return []
        return [r for r in self._runs.all() if r.workflow == old]

    def uses(self, kind: RenameKind, old: str) -> list[str]:
        count = len(self._using(kind, old))
        return [f"{count} run{'s' if count > 1 else ''}"] if count else []

    async def apply(self, kind: RenameKind, old: str, new: str) -> None:
        for run in self._using(kind, old):
            await self._runs.put(run.model_copy(update={"workflow": new}))

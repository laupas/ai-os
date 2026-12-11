from typing import Any

from aios.entities.workflows.workflow import Workflow
from aios.entities.workflows.workflow_samples import WorkflowSamples
from aios.renames.rename_kind import RenameKind
from aios.renames.rename_part import RenamePart
from aios.storage.collection import Collection

STEP_KEY = {
    RenameKind.AGENT: "agent",
    RenameKind.WEBHOOK: "webhook",
    RenameKind.WORKFLOW: "workflow",
}


class WorkflowReferences(RenamePart):
    """Workflow steps name agents, webhook destinations and workflows; a renamed
    workflow's examples go with it."""

    def __init__(
        self, workflows: Collection[Workflow], samples: Collection[WorkflowSamples] | None = None
    ) -> None:
        self._workflows = workflows
        self._samples = samples

    def uses(self, kind: RenameKind, old: str) -> list[str]:
        key = STEP_KEY.get(kind)
        if key is None:
            return []
        found = []
        for workflow in self._workflows.all():
            count = self._count(workflow.model_dump(mode="json"), key, old)
            if count:
                found.append(f"workflow {workflow.id} ({count} step{'s' if count > 1 else ''})")
        return found

    async def apply(self, kind: RenameKind, old: str, new: str) -> None:
        key = STEP_KEY.get(kind)
        if key is not None:
            for workflow in self._workflows.all():
                data = workflow.model_dump(mode="json")
                if self._count(data, key, old):
                    changed = self._replace(data, key, old, new)
                    await self._workflows.put(Workflow.model_validate(changed))
        if kind is RenameKind.WORKFLOW and self._samples is not None:
            kept = self._samples.get(old)
            if kept is not None:
                await self._samples.put(kept.model_copy(update={"id": new}))
                await self._samples.delete(old)

    @classmethod
    def _steps(cls, data: dict[str, Any]) -> list[Any]:
        return [data.get("steps"), *(data.get("unconnected") or [])]

    @classmethod
    def _count(cls, data: dict[str, Any], key: str, old: str) -> int:
        def count(steps: Any) -> int:
            total = 0
            for step in steps if isinstance(steps, list) else []:
                if isinstance(step, dict):
                    total += step.get(key) == old
                    total += sum(count(step.get(b)) for b in ("then", "else", "do"))
            return total

        return sum(count(s) for s in cls._steps(data))

    @classmethod
    def _replace(cls, data: dict[str, Any], key: str, old: str, new: str) -> dict[str, Any]:
        def walk(steps: Any) -> Any:
            if not isinstance(steps, list):
                return steps
            out = []
            for step in steps:
                if isinstance(step, dict):
                    step = {**step}
                    if step.get(key) == old:
                        step[key] = new
                    for branch in ("then", "else", "do"):
                        if branch in step:
                            step[branch] = walk(step[branch])
                out.append(step)
            return out

        return {
            **data,
            "steps": walk(data.get("steps")),
            "unconnected": [walk(c) for c in data.get("unconnected") or []],
        }

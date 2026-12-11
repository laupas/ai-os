from typing import Any

from aios.entities.users.user import User
from aios.entities.workflows.workflow_run import WorkflowRun
from aios.workflows.workflow_start_error import WorkflowStartError
from aios.workflows.workflow_starter import WorkflowStarter


class WorkflowsSlot(WorkflowStarter):
    """Stands in for the `WorkflowRunner` until it is connected at start: the tools
    are built before the engine, and workflow runs need the engine."""

    def __init__(self) -> None:
        self._target: WorkflowStarter | None = None

    def connect(self, target: WorkflowStarter) -> None:
        self._target = target

    async def start(
        self,
        workflow: str,
        user: User,
        inputs: dict[str, Any],
        started_by: str,
        trigger_id: str | None = None,
    ) -> WorkflowRun:
        if self._target is None:
            raise WorkflowStartError("workflows are not ready yet")
        return await self._target.start(workflow, user, inputs, started_by, trigger_id)

    async def wait(self, run_id: str, timeout_seconds: float | None = None) -> WorkflowRun:
        if self._target is None:
            raise WorkflowStartError("workflows are not ready yet")
        return await self._target.wait(run_id, timeout_seconds)

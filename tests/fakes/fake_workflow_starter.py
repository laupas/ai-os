from typing import Any

from aios.entities.users.user import User
from aios.entities.workflows.run_status import RunStatus
from aios.entities.workflows.workflow_run import WorkflowRun
from aios.workflows.workflow_start_error import WorkflowStartError
from aios.workflows.workflow_starter import WorkflowStarter


class FakeWorkflowStarter(WorkflowStarter):
    """Records the runs started and finishes each at once with `output`."""

    def __init__(self, output: Any = "Filed.") -> None:
        self.started: list[tuple[str, User, dict[str, Any], str]] = []
        self.output = output
        self.refuse: str | None = None

    async def start(
        self,
        workflow: str,
        user: User,
        inputs: dict[str, Any],
        started_by: str,
        trigger_id: str | None = None,
    ) -> WorkflowRun:
        if self.refuse:
            raise WorkflowStartError(self.refuse)
        self.started.append((workflow, user, inputs, started_by))
        return self._run(workflow, user, inputs, f"run{len(self.started)}")

    async def wait(self, run_id: str, timeout_seconds: float | None = None) -> WorkflowRun:
        workflow, user, inputs, _ = self.started[int(run_id.removeprefix("run")) - 1]
        run = self._run(workflow, user, inputs, run_id)
        return run.model_copy(update={"status": RunStatus.DONE, "output": self.output})

    @staticmethod
    def _run(workflow: str, user: User, inputs: dict[str, Any], run_id: str) -> WorkflowRun:
        return WorkflowRun.model_validate(
            {
                "id": run_id,
                "workflow": workflow,
                "definition": {},
                "user_id": user.id,
                "inputs": inputs,
                "started_by": "mail",
                "created_at": "2026-01-01T00:00:00Z",
                "updated_at": "2026-01-01T00:00:00Z",
            }
        )

from aios.entities.workflows.workflow_run import WorkflowRun
from aios.workflows.workflow_start_error import WorkflowStartError


class WorkflowSkippedError(WorkflowStartError):
    """A run that was not started, kept with status skipped (`WorkflowGate`)."""

    def __init__(self, message: str, run: WorkflowRun) -> None:
        super().__init__(message)
        self.run = run

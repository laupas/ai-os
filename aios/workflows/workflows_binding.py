from aios.bootstrap.startup_step import StartupStep
from aios.tools.workflows_slot import WorkflowsSlot
from aios.workflows.workflow_starter import WorkflowStarter


class WorkflowsBinding(StartupStep):
    """Connects the tools' stand-in to the workflow runner once both exist."""

    def __init__(self, slot: WorkflowsSlot, runner: WorkflowStarter) -> None:
        self._slot = slot
        self._runner = runner

    async def run(self) -> None:
        self._slot.connect(self._runner)

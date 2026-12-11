from abc import ABC, abstractmethod
from typing import Any

from aios.entities.users.user import User
from aios.entities.workflows.workflow_run import WorkflowRun


class WorkflowStarter(ABC):
    """Starts workflow runs and waits for them."""

    @abstractmethod
    async def start(
        self,
        workflow: str,
        user: User,
        inputs: dict[str, Any],
        started_by: str,
        trigger_id: str | None = None,
    ) -> WorkflowRun:
        """Starts a run as `user` and answers it at once. Raises
        `WorkflowStartError` when it may not or cannot start."""

    @abstractmethod
    async def wait(self, run_id: str, timeout_seconds: float | None = None) -> WorkflowRun:
        """The run once it is finished, or as it is when `timeout_seconds` passed."""

from abc import ABC, abstractmethod
from typing import Any

from aios.entities.workflows.step_kind import StepKind
from aios.entities.workflows.workflow_step import WorkflowStep
from aios.workflows.run_session import RunSession


class StepRunner(ABC):
    """Does the work of one kind of step and answers its output. It records what
    it was given on the step (`RunSession.update_step`) and raises
    `StepFailedError` when it cannot do its job."""

    @property
    @abstractmethod
    def kind(self) -> StepKind: ...

    @abstractmethod
    async def run(
        self, step: WorkflowStep, scope: dict[str, Any], session: RunSession, key: str
    ) -> Any: ...

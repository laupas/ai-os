from typing import Any

from aios.common.clock import Clock
from aios.entities.users.user import User
from aios.entities.workflows.run_status import RunStatus
from aios.entities.workflows.step_kind import StepKind
from aios.entities.workflows.step_result import StepResult
from aios.entities.workflows.step_status import StepStatus
from aios.entities.workflows.workflow_run import WorkflowRun
from aios.storage.collection import Collection


class RunSession:
    """A run while it executes: its document, written after every change, and the
    user it runs as."""

    def __init__(
        self, run: WorkflowRun, user: User, runs: Collection[WorkflowRun], clock: Clock
    ) -> None:
        self._run = run
        self._user = user
        self._runs = runs
        self._clock = clock
        self.steps_taken = 0

    @property
    def run(self) -> WorkflowRun:
        return self._run

    @property
    def user(self) -> User:
        return self._user

    async def save(self, **changes: Any) -> WorkflowRun:
        self._run = self._run.model_copy(update={**changes, "updated_at": self._clock.now()})
        await self._runs.put(self._run)
        return self._run

    def result(self, key: str) -> StepResult | None:
        return self._run.steps.get(key)

    async def started(self, key: str, step_id: str, kind: StepKind, attempts: int = 1) -> None:
        await self._put(
            StepResult(
                key=key,
                step_id=step_id,
                kind=kind,
                status=StepStatus.RUNNING,
                started_at=self._clock.now(),
                attempts=attempts,
            ),
            status=RunStatus.RUNNING,
        )

    async def update_step(self, key: str, **changes: Any) -> None:
        current = self._run.steps[key]
        await self._put(current.model_copy(update=changes))

    async def waiting(self, key: str) -> None:
        await self._put(
            self._run.steps[key].model_copy(update={"status": StepStatus.WAITING}),
            status=RunStatus.WAITING,
        )

    async def resumed(self, key: str) -> None:
        await self._put(
            self._run.steps[key].model_copy(update={"status": StepStatus.RUNNING}),
            status=RunStatus.RUNNING,
        )

    async def finished(
        self, key: str, status: StepStatus, output: Any = None, error: str | None = None
    ) -> None:
        current = self._run.steps[key]
        await self._put(
            current.model_copy(
                update={
                    "status": status,
                    "output": output,
                    "error": error,
                    "finished_at": self._clock.now(),
                }
            ),
            cost_usd=round(self._run.cost_usd + current.cost_usd, 6),
        )

    async def forget(self, keys: list[str]) -> None:
        await self.save(steps={k: v for k, v in self._run.steps.items() if k not in keys})

    async def _put(self, result: StepResult, **changes: Any) -> None:
        await self.save(steps={**self._run.steps, result.key: result}, **changes)

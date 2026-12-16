import asyncio
import contextlib
import logging
from collections.abc import Callable
from typing import Any

from aios.bootstrap.background_service import BackgroundService
from aios.common.clock import Clock
from aios.config.workflows_config import WorkflowsConfig
from aios.entities.users.user import User
from aios.entities.workflows.run_status import RunStatus
from aios.entities.workflows.step_status import StepStatus
from aios.entities.workflows.workflow_run import WorkflowRun
from aios.storage.collection import Collection
from aios.workflows.run_factory import RunFactory
from aios.workflows.workflow_executor import WorkflowExecutor
from aios.workflows.workflow_gate import WorkflowGate
from aios.workflows.workflow_skipped_error import WorkflowSkippedError
from aios.workflows.workflow_start_error import WorkflowStartError
from aios.workflows.workflow_starter import WorkflowStarter

log = logging.getLogger(__name__)


class WorkflowRunner(WorkflowStarter, BackgroundService):
    """Starts runs, each in a task of its own, stops and restarts them.

    A run a `WorkflowGate` holds back (a budget used up) is kept as skipped, and
    the start fails with the reason.

    At start it resumes the runs a restart interrupted (those another run called
    are resumed by that run). Old runs are deleted by the cleanup
    (`cleanup.workflow_runs`), not here.
    """

    def __init__(
        self,
        runs: Collection[WorkflowRun],
        factory: RunFactory,
        executor: WorkflowExecutor,
        clock: Clock,
        config: Callable[[], WorkflowsConfig],
        gate: WorkflowGate | None = None,
    ) -> None:
        self._gate = gate
        self._runs = runs
        self._factory = factory
        self._executor = executor
        self._clock = clock
        self._config = config
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._stopping: set[str] = set()

    async def run(self) -> None:
        for run in self._runs.all():
            if run.parent_run_id is None and not run.status.finished:
                log.info("resuming workflow run %s (%s)", run.id, run.workflow)
                self._launch(run.id)
        await asyncio.Event().wait()  # resuming done; runs go on in their own tasks

    async def start(
        self,
        workflow: str,
        user: User,
        inputs: dict[str, Any],
        started_by: str,
        trigger_id: str | None = None,
    ) -> WorkflowRun:
        limit = self._config().max_running
        if len(self._tasks) >= limit:
            raise WorkflowStartError(f"{limit} workflow runs are running already; try later")
        run = self._factory.make(workflow, user, inputs, started_by, trigger_id)
        reason = await self._gate.refusal(user, trigger_id) if self._gate else None
        if reason is not None:
            now = self._clock.now()
            skipped = run.model_copy(
                update={"status": RunStatus.SKIPPED, "error": reason, "finished_at": now}
            )
            await self._runs.put(skipped)
            log.warning("workflow %s for %s skipped: %s", workflow, user.name, reason)
            raise WorkflowSkippedError(reason, skipped)
        await self._runs.put(run)
        log.info("workflow %s started for %s (%s)", workflow, user.name, started_by)
        self._launch(run.id)
        return run

    async def wait(self, run_id: str, timeout_seconds: float | None = None) -> WorkflowRun:
        task = self._tasks.get(run_id)
        if task is not None:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(asyncio.shield(task), timeout_seconds)
        run = self._runs.get(run_id)
        if run is None:
            raise KeyError(run_id)
        return run

    def running(self, run_id: str) -> bool:
        return run_id in self._tasks

    async def cancel(self, run_id: str) -> bool:
        task = self._tasks.get(run_id)
        if task is None:
            return False
        self._stopping.add(run_id)
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
        return True

    async def restart(self, run_id: str, from_key: str | None = None) -> WorkflowRun:
        """Runs a finished run again from `from_key` (that step and all after it),
        or from its failed steps; what was done before is kept."""
        run = self._runs.get(run_id)
        if run is None or run.parent_run_id is not None:
            raise WorkflowStartError("no such run")
        if not run.status.finished or run_id in self._tasks:
            raise WorkflowStartError("the run is still going")
        keys = list(run.steps)
        if from_key is not None:
            if from_key not in run.steps:
                raise WorkflowStartError(f"the run has no step {from_key!r}")
            kept = keys[: keys.index(from_key)]
        else:
            kept = [k for k in keys if run.steps[k].status is StepStatus.DONE]
        # A step that holds others (if, foreach) is done only once they are.
        kept = [
            k
            for k in kept
            if not any(
                o.startswith(f"{k}/") or o.startswith(f"{k}[") for o in keys if o not in kept
            )
        ]
        restarted = run.model_copy(
            update={
                "steps": {k: run.steps[k] for k in kept},
                "status": RunStatus.RUNNING,
                "error": None,
                "finished_at": None,
                "updated_at": self._clock.now(),
            }
        )
        await self._runs.put(restarted)
        self._launch(run_id)
        return restarted

    def _launch(self, run_id: str) -> None:
        task = asyncio.create_task(self._drive(run_id))
        self._tasks[run_id] = task
        task.add_done_callback(lambda _: self._tasks.pop(run_id, None))

    async def _drive(self, run_id: str) -> None:
        try:
            await self._executor.execute(run_id)
        except asyncio.CancelledError:
            if run_id not in self._stopping:
                raise  # shutting down: resumed at the next start
            self._stopping.discard(run_id)
            await self._stopped(run_id)
        except Exception:
            log.exception("workflow run %s ended badly", run_id)

    async def _stopped(self, run_id: str) -> None:
        now = self._clock.now()
        for run in self._with_called(run_id):
            if run.status.finished:
                continue
            steps = {
                k: s.model_copy(
                    update={"status": StepStatus.FAILED, "error": "stopped", "finished_at": now}
                )
                if s.status in {StepStatus.RUNNING, StepStatus.WAITING}
                else s
                for k, s in run.steps.items()
            }
            await self._runs.put(
                run.model_copy(
                    update={
                        "status": RunStatus.CANCELLED,
                        "error": "stopped",
                        "steps": steps,
                        "finished_at": now,
                        "updated_at": now,
                    }
                )
            )

    def _with_called(self, run_id: str) -> list[WorkflowRun]:
        """The run and every run it called, however deep."""
        found: list[WorkflowRun] = []
        pending = [run_id]
        while pending:
            current = pending.pop()
            run = self._runs.get(current)
            if run is not None:
                found.append(run)
            pending.extend(r.id for r in self._runs.all() if r.parent_run_id == current)
        return found

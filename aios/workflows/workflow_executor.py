import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aios.common.clock import Clock
from aios.config.workflows_config import WorkflowsConfig
from aios.entities.users.user import User
from aios.entities.workflows.on_error import OnError
from aios.entities.workflows.run_status import RunStatus
from aios.entities.workflows.step_kind import StepKind
from aios.entities.workflows.step_status import StepStatus
from aios.entities.workflows.workflow import Workflow
from aios.entities.workflows.workflow_run import WorkflowRun
from aios.entities.workflows.workflow_step import WorkflowStep
from aios.storage.collection import Collection
from aios.workflows.run_conversation import RunConversation
from aios.workflows.run_declined_error import RunDeclinedError
from aios.workflows.run_factory import RunFactory
from aios.workflows.run_session import RunSession
from aios.workflows.step_failed_error import StepFailedError
from aios.workflows.step_runner import StepRunner
from aios.workflows.template_error import TemplateError
from aios.workflows.workflow_start_error import WorkflowStartError
from aios.workflows.workflow_templates import WorkflowTemplates

log = logging.getLogger(__name__)

Work = Callable[[], Awaitable[Any]]


class WorkflowExecutor:
    """Runs a run's steps in order, from where it stopped.

    A step that is done keeps its output and is not run again, so the same
    `execute` both starts a run and resumes it (after a restart, or a retry from a
    step). `if` and `foreach` are evaluated again each time: they only read what
    is recorded. A failed step is tried `retry` more times; then it fails the run,
    unless it says `on_error: continue`.

    A `workflow` step runs the called workflow as a run of its own, inside this
    one, and resumes it with this one.
    """

    def __init__(
        self,
        runs: Collection[WorkflowRun],
        users: Collection[User],
        runners: list[StepRunner],
        factory: RunFactory,
        conversation: RunConversation,
        templates: WorkflowTemplates,
        clock: Clock,
        config: Callable[[], WorkflowsConfig],
    ) -> None:
        self._runs = runs
        self._users = users
        self._runners = {r.kind: r for r in runners}
        self._factory = factory
        self._conversation = conversation
        self._templates = templates
        self._clock = clock
        self._config = config

    async def execute(self, run_id: str) -> WorkflowRun:
        run = self._runs.get(run_id)
        if run is None:
            raise KeyError(run_id)
        user = self._users.get(run.user_id)
        if user is None:
            failed = run.model_copy(
                update={
                    "status": RunStatus.FAILED,
                    "error": f"the user {run.user_id} does not exist",
                    "finished_at": self._clock.now(),
                }
            )
            await self._runs.put(failed)
            return failed
        session = RunSession(run, user, self._runs, self._clock)
        try:
            await session.save(status=RunStatus.RUNNING, error=None, finished_at=None)
            await self._conversation.open(session)
            workflow = Workflow.model_validate(run.definition)
            scope: dict[str, Any] = {
                "inputs": run.inputs,
                # A step that did not run (the other branch) gives nothing, not an
                # error; a name that is no step still is one.
                "steps": {s.id: {"output": None} for s in workflow.walk()},
                "run": {
                    "id": run.id,
                    "workflow": run.workflow,
                    "user": user.name,
                    "started_at": run.created_at.isoformat(),
                },
            }
            last = await self._steps(workflow.steps, "", scope, session)
            output = self._templates.fill(workflow.output, scope) if workflow.output else last
            await session.save(status=RunStatus.DONE, output=output, finished_at=self._clock.now())
        except RunDeclinedError as exc:
            await session.save(
                status=RunStatus.CANCELLED, error=str(exc), finished_at=self._clock.now()
            )
        except (StepFailedError, TemplateError, WorkflowStartError) as exc:
            await self._fail(session, str(exc))
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.exception("workflow run %s failed", run_id)
            await self._fail(session, f"{type(exc).__name__}: {exc}")
        return session.run

    async def _fail(self, session: RunSession, error: str) -> None:
        await session.save(status=RunStatus.FAILED, error=error, finished_at=self._clock.now())
        if session.run.parent_run_id is not None:
            return  # the calling run tells
        try:
            await self._conversation.tell(
                session, f"The workflow {session.run.workflow} failed: {error}"
            )
        except Exception:
            log.exception("could not tell %s that a run failed", session.user.name)

    async def _steps(
        self, steps: list[WorkflowStep], prefix: str, scope: dict[str, Any], session: RunSession
    ) -> Any:
        last: Any = None
        for step in steps:
            last = await self._step(step, prefix, scope, session)
        return last

    async def _step(
        self, step: WorkflowStep, prefix: str, scope: dict[str, Any], session: RunSession
    ) -> Any:
        key = prefix + step.id
        session.steps_taken += 1
        limit = self._config().max_steps
        if session.steps_taken > limit:
            raise StepFailedError(f"the run took more than {limit} steps")
        if step.kind is StepKind.IF:
            return await self._if(step, key, scope, session)
        if step.kind is StepKind.FOREACH:
            return await self._foreach(step, key, scope, session)
        runner = self._runners.get(step.kind)
        if step.kind is StepKind.WORKFLOW:
            work: Work = lambda: self._call(step, key, scope, session)  # noqa: E731
        elif runner is None:
            raise StepFailedError(f"step {step.id}: {step.kind} steps cannot run here")
        else:
            work = lambda: runner.run(step, scope, session, key)  # noqa: E731
        return await self._leaf(step, key, scope, session, work)

    async def _leaf(
        self,
        step: WorkflowStep,
        key: str,
        scope: dict[str, Any],
        session: RunSession,
        work: Work,
    ) -> Any:
        done = session.result(key)
        if done is not None and (
            done.status is StepStatus.DONE
            or (done.status is StepStatus.FAILED and step.on_error is OnError.CONTINUE)
        ):
            scope["steps"][step.id] = {"output": done.output}
            return done.output
        child = done.run_id if done is not None else None
        error = ""
        for attempt in range(1, step.retry + 2):
            await session.started(key, step.id, step.kind, attempt)
            if child is not None:
                await session.update_step(key, run_id=child)
                child = None
            try:
                if step.timeout_seconds is None:
                    output = await work()
                else:
                    output = await asyncio.wait_for(work(), step.timeout_seconds)
            except RunDeclinedError as exc:
                await session.finished(key, StepStatus.FAILED, error=str(exc))
                raise
            except (StepFailedError, TemplateError, WorkflowStartError) as exc:
                error = str(exc)
            except TimeoutError:
                error = f"no result within {step.timeout_seconds} seconds"
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                log.exception("workflow step %s failed", key)
                error = f"{type(exc).__name__}: {exc}"
            else:
                await session.finished(key, StepStatus.DONE, output=output)
                scope["steps"][step.id] = {"output": output}
                return output
            await session.finished(key, StepStatus.FAILED, error=error)
        if step.on_error is OnError.CONTINUE:
            scope["steps"][step.id] = {"output": None}
            return None
        raise StepFailedError(f"step {step.id}: {error}")

    async def _if(
        self, step: WorkflowStep, key: str, scope: dict[str, Any], session: RunSession
    ) -> Any:
        assert step.condition is not None
        await session.started(key, step.id, step.kind)
        try:
            value = bool(self._templates.evaluate(step.condition, scope))
        except TemplateError as exc:
            await session.finished(key, StepStatus.FAILED, error=str(exc))
            raise StepFailedError(f"step {step.id}: {exc}") from exc
        await session.update_step(key, input={"if": step.condition, "value": value})
        branch, name = (step.then, "then") if value else (step.otherwise, "else")
        output = await self._steps(branch, f"{key}/{name}/", scope, session)
        await session.finished(key, StepStatus.DONE, output=output)
        scope["steps"][step.id] = {"output": output}
        return output

    async def _foreach(
        self, step: WorkflowStep, key: str, scope: dict[str, Any], session: RunSession
    ) -> Any:
        assert step.foreach is not None
        await session.started(key, step.id, step.kind)
        try:
            items = self._templates.evaluate(step.foreach, scope)
            if isinstance(items, dict):
                items = [{"key": k, "value": v} for k, v in items.items()]
            if not isinstance(items, (list, tuple)):
                raise TemplateError(f"{step.foreach!r} gives {type(items).__name__}, not a list")
            limit = self._config().max_items
            if len(items) > limit:
                raise TemplateError(f"{len(items)} items, more than the {limit} allowed")
        except TemplateError as exc:
            await session.finished(key, StepStatus.FAILED, error=str(exc))
            raise StepFailedError(f"step {step.id}: {exc}") from exc
        await session.update_step(key, input={"foreach": step.foreach, "items": len(items)})
        outputs = []
        for index, item in enumerate(items):
            inner = {**scope, step.item: item, "index": index}
            outputs.append(await self._steps(step.do, f"{key}[{index}]/", inner, session))
        await session.finished(key, StepStatus.DONE, output=outputs)
        scope["steps"][step.id] = {"output": outputs}
        return outputs

    async def _call(
        self, step: WorkflowStep, key: str, scope: dict[str, Any], session: RunSession
    ) -> Any:
        assert step.workflow is not None
        known = session.result(key)
        child = self._runs.get(known.run_id) if known is not None and known.run_id else None
        if child is None or child.status in {RunStatus.FAILED, RunStatus.CANCELLED}:
            inputs = self._templates.fill(step.inputs, scope)
            await session.update_step(key, input={"workflow": step.workflow, "inputs": inputs})
            child = self._factory.make(
                step.workflow, session.user, inputs, "workflow", parent=session.run
            )
            await self._runs.put(child)
            await session.update_step(key, run_id=child.id)
        if not child.status.finished:
            try:
                child = await self.execute(child.id)
            except asyncio.CancelledError:
                raise
        await session.update_step(key, cost_usd=child.cost_usd)
        if child.status is RunStatus.DONE:
            return child.output
        if child.status is RunStatus.CANCELLED:
            raise RunDeclinedError(f"the workflow {step.workflow} was stopped: {child.error}")
        raise StepFailedError(f"the workflow {step.workflow} failed: {child.error}")

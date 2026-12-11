from typing import Any

from pydantic import ValidationError

from aios.common.clock import Clock
from aios.common.id_generator import IdGenerator
from aios.entities.users.user import User
from aios.entities.workflows.step_kind import StepKind
from aios.entities.workflows.workflow_run import WorkflowRun
from aios.entities.workflows.workflow_samples import WorkflowSamples
from aios.entities.workflows.workflow_step import WorkflowStep
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.workflows.run_session import RunSession
from aios.workflows.step_failed_error import StepFailedError
from aios.workflows.step_runner import StepRunner
from aios.workflows.template_error import TemplateError
from aios.workflows.workflow_templates import WorkflowTemplates

Raw = dict[str, Any]


class StepTester:
    """Runs one step of a workflow being edited, on the example data of the steps
    before it, and answers what it gives: an agent's turn, a message or a post
    happen for real (with their approvals); a question is not asked (its first
    answer stands in); `if` and `foreach` only evaluate. Nothing of it is kept as a
    run."""

    def __init__(
        self,
        runners: list[StepRunner],
        templates: WorkflowTemplates,
        clock: Clock,
        ids: IdGenerator,
    ) -> None:
        self._runners = {r.kind: r for r in runners}
        self._templates = templates
        self._clock = clock
        self._ids = ids

    async def test(self, workflow: Raw, step_id: str, user: User, samples: WorkflowSamples) -> Any:
        found = self._find(workflow, step_id)
        if found is None:
            raise StepFailedError(f"no step called {step_id!r}")
        raw, loops = found
        try:
            step = WorkflowStep.model_validate(raw)
        except ValidationError as exc:
            problems = "; ".join(str(e["msg"]).removeprefix("Value error, ") for e in exc.errors())
            raise StepFailedError(problems) from exc
        scope: dict[str, Any] = {
            "inputs": samples.inputs,
            "steps": {
                **{s.get("id"): {"output": None} for s in self._all(workflow)},
                **{k: {"output": v.output} for k, v in samples.steps.items()},
            },
            "run": {"id": "test", "workflow": str(workflow.get("id", "")), "user": user.name},
        }
        for loop in loops:  # the first item of each loop it sits in
            try:
                items = self._templates.evaluate(str(loop.get("foreach", "")), scope)
            except TemplateError:
                items = []
            scope[str(loop.get("item") or "item")] = (
                items[0] if isinstance(items, list) and items else None
            )
            scope["index"] = 0
        try:
            return await self._run(step, scope, user, workflow)
        except TemplateError as exc:
            raise StepFailedError(str(exc)) from exc

    async def _run(
        self, step: WorkflowStep, scope: dict[str, Any], user: User, workflow: Raw
    ) -> Any:
        if step.kind is StepKind.IF:
            return bool(self._templates.evaluate(step.condition or "", scope))
        if step.kind is StepKind.FOREACH:
            return self._templates.evaluate(step.foreach or "", scope)
        if step.kind is StepKind.APPROVE:
            return step.options[0] if step.options else "Yes"
        if step.kind is StepKind.WORKFLOW:
            raise StepFailedError("test the called workflow on its own page")
        runner = self._runners[step.kind]
        now = self._clock.now()
        run = WorkflowRun(
            id=self._ids.new_id(),
            workflow=str(workflow.get("id", "test")),
            definition={},
            user_id=user.id,
            started_by="test",
            created_at=now,
            updated_at=now,
        )
        runs: Collection[WorkflowRun] = Collection(
            CollectionDefinition(name="workflow-test-runs", entity=WorkflowRun),
            InMemoryDocumentStore(),
        )
        session = RunSession(run, user, runs, self._clock)
        await session.started(step.id, step.id, step.kind)
        return await runner.run(step, scope, session, step.id)

    @classmethod
    def _all(cls, workflow: Raw) -> list[Raw]:
        """Every raw step with an id, those inside others too."""
        found: list[Raw] = []

        def visit(steps: Any) -> None:
            for step in steps if isinstance(steps, list) else []:
                if isinstance(step, dict) and isinstance(step.get("id"), str):
                    found.append(step)
                    for branch in ("then", "else", "do"):
                        visit(step.get(branch))

        for chain in [workflow.get("steps"), *(workflow.get("unconnected") or [])]:
            visit(chain)
        return found

    @classmethod
    def _find(cls, workflow: Raw, step_id: str) -> tuple[Raw, list[Raw]] | None:
        """The raw step and the `foreach` steps it sits in, outermost first."""

        def search(steps: Any, loops: list[Raw]) -> tuple[Raw, list[Raw]] | None:
            for step in steps if isinstance(steps, list) else []:
                if not isinstance(step, dict):
                    continue
                if step.get("id") == step_id:
                    return step, loops
                inner = loops + [step] if step.get("foreach") is not None else loops
                for branch in ("then", "else", "do"):
                    hit = search(step.get(branch), inner if branch == "do" else loops)
                    if hit:
                        return hit
            return None

        for chain in [workflow.get("steps"), *(workflow.get("unconnected") or [])]:
            hit = search(chain, [])
            if hit:
                return hit
        return None

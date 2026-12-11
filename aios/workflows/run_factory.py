from collections.abc import Callable
from typing import Any

from jsonschema import Draft202012Validator

from aios.common.clock import Clock
from aios.common.id_generator import IdGenerator
from aios.config.workflows_config import WorkflowsConfig
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.entities.workflows.workflow import Workflow
from aios.entities.workflows.workflow_run import WorkflowRun
from aios.storage.collection import Collection
from aios.users.audience import Audience
from aios.users.authorizer import Authorizer
from aios.workflows.workflow_start_error import WorkflowStartError


class RunFactory:
    """Makes the document of a new run, after checking that it may start: the
    workflow exists and is on, the user may chat and is in its `available_to`,
    the inputs fit its schema, and a called workflow is not nested too deep."""

    def __init__(
        self,
        workflows: Collection[Workflow],
        audience: Audience,
        authorizer: Authorizer,
        ids: IdGenerator,
        clock: Clock,
        config: Callable[[], WorkflowsConfig],
    ) -> None:
        self._workflows = workflows
        self._audience = audience
        self._authorizer = authorizer
        self._ids = ids
        self._clock = clock
        self._config = config

    def make(
        self,
        name: str,
        user: User,
        inputs: dict[str, Any],
        started_by: str,
        trigger_id: str | None = None,
        parent: WorkflowRun | None = None,
    ) -> WorkflowRun:
        workflow = self._workflows.get(name)
        if workflow is None or not workflow.enabled:
            raise WorkflowStartError(f"no workflow called {name!r} is on")
        if not self._authorizer.has(user, Permission.CHAT):
            raise WorkflowStartError(f"{user.name} may not use ai-os")
        if not self._audience.includes(user, workflow.available_to):
            raise WorkflowStartError(f"the workflow {name} is not available to {user.name}")
        depth = parent.depth + 1 if parent is not None else 0
        if depth > self._config().max_depth:
            raise WorkflowStartError(
                f"workflows call each other more than {self._config().max_depth} deep"
            )
        problems = self.problems(workflow, inputs)
        if problems:
            raise WorkflowStartError(f"the inputs do not fit {name}: {'; '.join(problems)}")
        now = self._clock.now()
        return WorkflowRun(
            id=self._ids.new_id(),
            workflow=workflow.id,
            definition=workflow.model_dump(mode="json"),
            user_id=user.id,
            inputs=inputs,
            started_by=started_by,
            trigger_id=trigger_id,
            parent_run_id=parent.id if parent is not None else None,
            depth=depth,
            created_at=now,
            updated_at=now,
        )

    @staticmethod
    def problems(workflow: Workflow, inputs: dict[str, Any]) -> list[str]:
        return [
            f"{'.'.join(str(p) for p in e.absolute_path) or 'inputs'}: {e.message}"
            for e in Draft202012Validator(workflow.inputs).iter_errors(inputs)
        ]

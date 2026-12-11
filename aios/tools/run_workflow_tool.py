import json
from contextlib import nullcontext
from typing import Any

from aios.entities.users.user import User
from aios.entities.workflows.run_status import RunStatus
from aios.entities.workflows.workflow import Workflow
from aios.storage.collection import Collection
from aios.tools.aios_tool import AiosTool
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError
from aios.users.audience import Audience
from aios.workflows.workflow_start_error import WorkflowStartError
from aios.workflows.workflow_starter import WorkflowStarter

WAIT_SECONDS = 600


class RunWorkflowTool(AiosTool):
    """Starts a workflow as the turn's user. Whether that needs approval is decided
    by `RunWorkflowApprovalRule` before this runs. It waits for the run (up to ten
    minutes) and answers its result, unless told not to wait."""

    NAME = "run_workflow"

    def __init__(
        self, workflows: Collection[Workflow], starter: WorkflowStarter, audience: Audience
    ) -> None:
        self._workflows = workflows
        self._starter = starter
        self._audience = audience

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def description(self) -> str:
        return "Start a workflow: fixed steps that run the same way every time."

    @property
    def input_schema(self) -> dict[str, Any]:
        return self._schema([])

    def description_for(self, context: ToolContext) -> str:
        usable = self._usable(context.user)
        if not usable:
            return "Start a workflow. None is available."
        lines = [
            f"- {w.id}: {w.description or 'no description'} "
            f"Inputs: {json.dumps(w.inputs.get('properties', {}), ensure_ascii=False)}"
            f"{' Required: ' + ', '.join(w.inputs['required']) if w.inputs.get('required') else ''}"
            for w in usable
        ]
        return (
            "Start a workflow: fixed steps that run the same way every time, as the user. "
            "It may need a human's approval, which is asked automatically. By default it "
            "waits for the result; with wait false it answers the run's id at once and the "
            "run goes on by itself. Workflows:\n" + "\n".join(lines)
        )

    def input_schema_for(self, context: ToolContext) -> dict[str, Any]:
        return self._schema([w.id for w in self._usable(context.user)])

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        inputs = args.get("inputs") or {}
        if not isinstance(inputs, dict):
            raise ToolError("`inputs` must be an object.")
        try:
            run = await self._starter.start(str(args["workflow"]), context.user, inputs, "agent")
        except WorkflowStartError as exc:
            raise ToolError(str(exc)) from exc
        if args.get("wait") is False:
            return f"Started run {run.id} of {run.workflow}; it goes on by itself."
        # Its steps are turns of their own: the slot is theirs while this one waits,
        # and the wait (at most WAIT_SECONDS) is not this turn's work time.
        async with (
            context.deadline.waiting() if context.deadline is not None else nullcontext(),
            context.slot.lend() if context.slot is not None else nullcontext(),
        ):
            run = await self._starter.wait(run.id, WAIT_SECONDS)
        if run.status is RunStatus.DONE:
            return (
                json.dumps(run.output, ensure_ascii=False)
                if not isinstance(run.output, str)
                else run.output
            )
        if not run.status.finished:
            return f"Run {run.id} of {run.workflow} is still {run.status}; it goes on by itself."
        raise ToolError(f"The workflow {run.workflow} {run.status}: {run.error}")

    def _usable(self, user: User) -> list[Workflow]:
        return sorted(
            (
                w
                for w in self._workflows.all()
                if w.enabled and self._audience.includes(user, w.available_to)
            ),
            key=lambda w: w.id,
        )

    @staticmethod
    def _schema(names: list[str]) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "workflow": {"type": "string", "enum": names or ["none"]},
                "inputs": {"type": "object", "description": "As the workflow declares them"},
                "wait": {"type": "boolean", "description": "Wait for the result (default true)"},
            },
            "required": ["workflow"],
        }

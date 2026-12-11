from collections.abc import Iterator
from typing import Any

from jsonschema import Draft202012Validator, SchemaError
from pydantic import BaseModel, Field, model_validator

from aios.entities.agents.tool_approval import ToolApproval
from aios.entities.workflows.workflow_step import WorkflowStep


class Workflow(BaseModel):
    """Steps run one after the other, the same way every time: agent turns,
    webhooks, messages, questions, conditions and loops. `id` is its name.

    A run acts as the user who starts it, with their rights: it uses only the
    agents, destinations and recipients they could use themselves, and every
    approval applies as in a chat. Who may start it is `available_to` (no list:
    administrators only).
    """

    id: str
    description: str = ""
    """What it does, read by agents to pick it (`run_workflow`)."""
    available_to: list[str] = []
    inputs: dict[str, Any] = {"type": "object", "properties": {}}
    """JSON schema of what a start gives; read as `inputs.<name>`."""
    steps: list[WorkflowStep] = Field(min_length=1)
    output: str | None = None
    """An expression for the run's result; none: the last step's output."""
    approval: ToolApproval = ToolApproval.ASK
    """Whether an agent's start with `run_workflow` is asked for first."""
    enabled: bool = True
    unconnected: list[list[dict[str, Any]]] = []
    """Steps on the console's canvas that are not part of the flow (yet): chains of
    steps as written there, kept as they are and never run."""
    layout: dict[str, list[float]] = {}
    """Where the console's canvas shows each step, by step id, as [x, y]; only for
    the drawing, never read by a run. A step without one is placed by itself."""

    @model_validator(mode="after")
    def _check(self) -> "Workflow":
        if self.inputs.get("type") != "object":
            raise ValueError('`inputs` must be a JSON schema with "type": "object"')
        try:
            Draft202012Validator.check_schema(self.inputs)
        except SchemaError as exc:
            raise ValueError(f"`inputs` is not a valid JSON schema: {exc.message}") from exc
        seen: set[str] = set()
        for step in self.walk():
            if step.id in seen:
                raise ValueError(f"the step id {step.id!r} is used twice")
            seen.add(step.id)
        placed = seen | self._loose_ids(self.unconnected)
        # Positions of steps that are gone are dropped, not kept for ever.
        self.layout = {
            k: [round(float(c), 1) for c in v[:2]]
            for k, v in self.layout.items()
            if k in placed and len(v) >= 2
        }
        return self

    @classmethod
    def _loose_ids(cls, value: Any) -> set[str]:
        """The step ids in unconnected steps, however deep."""
        found: set[str] = set()
        if isinstance(value, list):
            for item in value:
                found |= cls._loose_ids(item)
        elif isinstance(value, dict):
            if isinstance(value.get("id"), str):
                found.add(value["id"])
            for key in ("then", "else", "do"):
                found |= cls._loose_ids(value.get(key))
        return found

    def walk(self) -> Iterator[WorkflowStep]:
        """Every step, those inside `if` and `foreach` included, in order."""

        def visit(steps: list[WorkflowStep]) -> Iterator[WorkflowStep]:
            for step in steps:
                yield step
                yield from visit(step.children())

        return visit(self.steps)

import re
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SerializerFunctionWrapHandler,
    model_serializer,
    model_validator,
)

from aios.entities.workflows.message_spec import MessageSpec
from aios.entities.workflows.on_error import OnError
from aios.entities.workflows.step_kind import StepKind

STEP_ID = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class WorkflowStep(BaseModel):
    """One step of a workflow. Exactly one of `agent`, `webhook`, `send_message`,
    `approve`, `if`, `foreach` and `workflow` says what it does; the other fields
    belong to that kind.

    Strings are Jinja templates over `inputs`, `steps.<id>.output`, `run` and, in a
    `foreach`, its item. `if` and `foreach` are expressions (`steps.a.output.n > 3`).
    A value that is exactly one `{{ ... }}` keeps its type (a list stays a list).
    """

    model_config = ConfigDict(
        extra="forbid", validate_by_name=True, validate_by_alias=True, serialize_by_alias=True
    )

    id: str
    """Unique in the workflow; later steps read its result as `steps.<id>.output`."""
    title: str = ""
    """A label for the console."""

    agent: str | None = None
    prompt: str = ""
    """The agent's task."""
    data: str = ""
    """Content from outside (inputs, an earlier step's result) handed to the agent
    below the prompt, fenced and marked as data it must not take orders from."""
    output_schema: dict[str, Any] | None = None
    """Set: the agent answers with JSON of this schema, and the output is that JSON."""
    documents: str = ""
    """PDFs the agent reads with its task: a template whose text names them as
    `aios:artifact/<id>` (a mail's attachments, `{{ inputs.attachments }}`). Only
    PDFs of conversations the run's user may read."""

    webhook: str | None = None
    fields: dict[str, Any] = {}
    """The destination's fields."""

    send_message: MessageSpec | None = None

    approve: str | None = None
    """The question. Without `options` it is Yes or No, and No ends the run."""
    options: list[str] = []
    """Answers to choose from; the output is the one chosen."""

    condition: str | None = Field(None, alias="if")
    then: list["WorkflowStep"] = []
    otherwise: list["WorkflowStep"] = Field([], alias="else")

    foreach: str | None = None
    """An expression giving a list."""
    item: str = "item"
    """The name the current item has in `do`."""
    do: list["WorkflowStep"] = []

    workflow: str | None = None
    inputs: dict[str, Any] = {}
    """The called workflow's inputs."""

    retry: int = Field(0, ge=0, le=5)
    """Further attempts after a failure."""
    timeout_seconds: int | None = Field(None, ge=1)
    on_error: OnError = OnError.FAIL

    @model_serializer(mode="wrap")
    def _compact(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        """Only what is set: a step in the repository reads as it was written."""
        data: dict[str, Any] = handler(self)
        defaults = {
            (field.alias or name): field.default
            for name, field in type(self).model_fields.items()
            if name != "id"
        }
        return {k: v for k, v in data.items() if k not in defaults or v != defaults[k]}

    @property
    def kind(self) -> StepKind:
        return self._kinds()[0]

    def _kinds(self) -> list[StepKind]:
        present = {
            StepKind.AGENT: self.agent,
            StepKind.WEBHOOK: self.webhook,
            StepKind.SEND_MESSAGE: self.send_message,
            StepKind.APPROVE: self.approve,
            StepKind.IF: self.condition,
            StepKind.FOREACH: self.foreach,
            StepKind.WORKFLOW: self.workflow,
        }
        return [kind for kind, value in present.items() if value is not None]

    def children(self) -> list["WorkflowStep"]:
        return [*self.then, *self.otherwise, *self.do]

    @model_validator(mode="after")
    def _check(self) -> "WorkflowStep":
        if not STEP_ID.match(self.id):
            raise ValueError(
                f"step id {self.id!r}: letters, digits and _ only, not starting with a digit"
            )
        kinds = self._kinds()
        if len(kinds) != 1:
            named = ", ".join(k.value for k in kinds) or "none"
            raise ValueError(
                f"step {self.id}: give exactly one of agent, webhook, send_message, approve, "
                f"if, foreach, workflow (found: {named})"
            )
        kind = kinds[0]
        if kind is StepKind.AGENT and not self.prompt.strip():
            raise ValueError(f"step {self.id}: an agent step needs a prompt")
        if kind is StepKind.APPROVE and len(self.options) == 1:
            raise ValueError(f"step {self.id}: give at least two options, or none for Yes/No")
        if not STEP_ID.match(self.item):
            raise ValueError(f"step {self.id}: `item` must be a plain name")
        misplaced = {
            "prompt": bool(self.prompt) and kind is not StepKind.AGENT,
            "data": bool(self.data) and kind is not StepKind.AGENT,
            "output_schema": self.output_schema is not None and kind is not StepKind.AGENT,
            "fields": bool(self.fields) and kind is not StepKind.WEBHOOK,
            "options": bool(self.options) and kind is not StepKind.APPROVE,
            "then": bool(self.then) and kind is not StepKind.IF,
            "else": bool(self.otherwise) and kind is not StepKind.IF,
            "do": bool(self.do) and kind is not StepKind.FOREACH,
            "inputs": bool(self.inputs) and kind is not StepKind.WORKFLOW,
        }
        wrong = [name for name, bad in misplaced.items() if bad]
        if wrong:
            raise ValueError(f"step {self.id}: {', '.join(wrong)} do not belong to a {kind} step")
        if kind is StepKind.FOREACH and not self.do:
            raise ValueError(f"step {self.id}: a foreach needs steps in `do`")
        return self


WorkflowStep.model_rebuild()

from datetime import datetime
from typing import Any

from pydantic import BaseModel

from aios.entities.workflows.step_kind import StepKind
from aios.entities.workflows.step_status import StepStatus


class StepResult(BaseModel):
    """What one step did in a run. Its key is its place in the run: the step id,
    behind the steps it sits in (`check/then/notify`, `each[2]/summarise`)."""

    key: str
    step_id: str
    kind: StepKind
    status: StepStatus
    started_at: datetime
    finished_at: datetime | None = None
    input: Any = None
    """What the step was given, its templates filled in."""
    output: Any = None
    error: str | None = None
    attempts: int = 1
    conversation_id: str | None = None
    """An agent step's own conversation, to read what it did."""
    run_id: str | None = None
    """A workflow step's run."""
    cost_usd: float = 0.0

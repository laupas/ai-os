from datetime import datetime
from typing import Any

from pydantic import BaseModel

from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.workflows.run_status import RunStatus
from aios.entities.workflows.step_result import StepResult


class WorkflowRun(BaseModel):
    """One run of a workflow, kept in the data dir (not in git) and written after
    every step, so a restart goes on where it stopped.

    It keeps the workflow as it was when the run started: a change made meanwhile
    applies from the next run on.
    """

    id: str
    workflow: str
    definition: dict[str, Any]
    """The workflow at the start of the run."""
    user_id: str
    """Who it runs as."""
    inputs: dict[str, Any] = {}
    status: RunStatus = RunStatus.RUNNING
    started_by: str
    """`console`, `api`, `agent`, `trigger` or `workflow`."""
    trigger_id: str | None = None
    parent_run_id: str | None = None
    """Set for a run another run's `workflow` step started; that run resumes it."""
    depth: int = 0
    steps: dict[str, StepResult] = {}
    """By key, in the order they ran."""
    output: Any = None
    error: str | None = None
    conversation_id: str | None = None
    """Its conversation: where questions are asked and failures told."""
    binding: ChannelBinding | None = None
    reached: bool = False
    """Whether its conversation was opened on the user's chat channels yet; it is
    only when there is something to ask or tell."""
    cost_usd: float = 0.0
    created_at: datetime
    updated_at: datetime
    finished_at: datetime | None = None

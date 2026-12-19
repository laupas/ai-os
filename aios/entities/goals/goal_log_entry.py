from datetime import datetime

from pydantic import BaseModel

from aios.entities.goals.goal_log_kind import GoalLogKind


class GoalLogEntry(BaseModel):
    """One line of a goal's log: what happened, who did it, and where."""

    at: datetime
    author: str
    """The user who did it (in the console, or whose turn it was), or `ai-os`."""
    agent: str | None = None
    """The agent that did it in that user's turn; None for the person themselves."""
    kind: GoalLogKind
    text: str
    conversation_id: str | None = None
    """The conversation it happened in."""
    trigger_id: str | None = None
    """The trigger whose run that conversation is, or `goal:<id>` for a follow-up."""
    workflow_run_id: str | None = None
    """The workflow run that conversation belongs to."""
    workflow: str | None = None
    """That run's workflow, for a link to it."""

from pydantic import BaseModel


class GoalPlace(BaseModel):
    """Where something done to a goal happened, for its log line."""

    conversation_id: str | None = None
    trigger_id: str | None = None
    workflow_run_id: str | None = None
    workflow: str | None = None

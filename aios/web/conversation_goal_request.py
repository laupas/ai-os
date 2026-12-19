from pydantic import BaseModel, ConfigDict


class ConversationGoalRequest(BaseModel):
    """The goal a conversation belongs to; None for none."""

    model_config = ConfigDict(extra="forbid")

    goal_id: str | None = None

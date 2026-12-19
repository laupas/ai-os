from pydantic import BaseModel, ConfigDict, Field


class GoalNoteRequest(BaseModel):
    """A line for a goal's log, from the console."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=4000)

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from aios.entities.goals.goal_state import GoalState
from aios.entities.goals.goal_wait import GoalWait


class GoalChange(BaseModel):
    """What to change on a goal. Only the fields given change (`model_fields_set`):
    a field given as null is cleared, one left out stays."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(None, min_length=1, max_length=200)
    done_when: str | None = Field(None, max_length=2000)
    due_on: date | None = None
    state: GoalState | None = None
    next_steps: list[str] | None = Field(None, max_length=20)
    waiting_on: GoalWait | None = None
    agent: str | None = None
    note: str | None = Field(None, max_length=4000)
    """A line for the log: what happened."""

    def given(self, field: str) -> bool:
        return field in self.model_fields_set

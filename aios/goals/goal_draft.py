from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from aios.entities.goals.goal_state import GoalState
from aios.entities.goals.goal_wait import GoalWait


class GoalDraft(BaseModel):
    """A new goal as the console or `goal_create` describes it; its owner is decided
    apart (`GoalOwnerCheck`)."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    done_when: str = Field("", max_length=2000)
    due_on: date | None = None
    state: GoalState = GoalState.OPEN
    next_steps: list[str] = Field(default=[], max_length=20)
    waiting_on: GoalWait | None = None
    agent: str | None = None

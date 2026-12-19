from datetime import date, datetime
from typing import ClassVar

from pydantic import BaseModel, Field, model_validator

from aios.entities.goals.goal_log_entry import GoalLogEntry
from aios.entities.goals.goal_state import GoalState
from aios.entities.goals.goal_wait import GoalWait


class Goal(BaseModel):
    """A long-running objective ai-os follows across conversations and days: "find
    a plumber and book a date before Friday", "follow the claim until it is paid".

    It belongs to one user or one team (`owner_user_id` or `owner_team_id`). Who
    sees and changes it is decided by `GoalAccess`, never by the collection, which no
    agent reaches. The conversations that belong to it carry its id
    (`Conversation.goal_id`); its follow-up checks are trigger runs recorded under
    `check_trigger_id`.
    """

    CHECK_PREFIX: ClassVar[str] = "goal:"
    MAX_LOG: ClassVar[int] = 500

    id: str
    title: str = Field(min_length=1, max_length=200)
    done_when: str = Field("", max_length=2000)
    """What done looks like, in words."""
    owner_user_id: str | None = None
    owner_team_id: str | None = None
    created_by: str
    """Who made it: a follow-up of a team's goal runs with their rights."""
    due_on: date | None = None
    state: GoalState = GoalState.OPEN
    next_steps: list[str] = Field(default=[], max_length=20)
    waiting_on: GoalWait | None = None
    agent: str | None = None
    """The agent responsible: its follow-ups go to it; None asks the orchestrator."""
    log: list[GoalLogEntry] = []
    """Newest last, at most `MAX_LOG` lines."""
    next_check_at: datetime | None = None
    """When the next follow-up is due: set while it waits, cleared when it ends."""
    overdue_noticed_at: datetime | None = None
    """When its owner was told it is overdue; cleared when the due date moves."""
    ended_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    @model_validator(mode="after")
    def _one_owner(self) -> "Goal":
        if (self.owner_user_id is None) == (self.owner_team_id is None):
            raise ValueError("a goal belongs to one user or one team")
        return self

    @property
    def check_trigger_id(self) -> str:
        """The id its follow-up runs are recorded under (`TriggerRun.trigger_id`)."""
        return f"{self.CHECK_PREFIX}{self.id}"

from pydantic import Field

from aios.goals.goal_draft import GoalDraft


class GoalCreateRequest(GoalDraft):
    """A new goal from the console: the draft and whom it is for."""

    owner: str = Field("", max_length=200)
    """Empty for the caller, `user:<id>`, or `team:<id>`."""

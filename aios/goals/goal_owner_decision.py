from pydantic import BaseModel

from aios.goals.goal_owner_verdict import GoalOwnerVerdict


class GoalOwnerDecision(BaseModel):
    """Who a new goal would belong to, and whether it may be given to them."""

    verdict: GoalOwnerVerdict
    owner_user_id: str | None = None
    owner_team_id: str | None = None
    label: str = ""
    """How to name the owner: a user's name, or `the team <name>`."""
    reason: str = ""
    """Why it is refused."""

from pydantic import BaseModel, Field

from aios.entities.approvals.allow_reach import AllowReach
from aios.entities.approvals.allow_scope import AllowScope


class AllowRequest(BaseModel):
    """An approver's "allow from now on", sent with their Yes."""

    scope: AllowScope
    keys: list[str] | None = Field(default=None, max_length=20)
    """`pattern`: the arguments that must stay the same; None: the offered ones
    (`AllowOffer.target_keys`)."""
    days: int | None = Field(default=None, ge=0, le=365)
    """How long it lasts; None: `approval.rule_days`; 0: no end."""
    reach: AllowReach = AllowReach.PERSON
    """Whose calls it covers: the person the question was asked for (the default),
    a team (`team_id`), or everyone."""
    team_id: str | None = Field(default=None, max_length=200)

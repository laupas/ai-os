from enum import StrEnum


class ApprovalReach(StrEnum):
    """How someone comes to answer an approval, for the console's tabs."""

    MINE = "mine"
    """Asked for them."""
    TEAM = "team"
    """Asked for someone in one of their teams (`approve_team`)."""
    ALL = "all"
    """Anyone's: as an administrator, or holding the right it names."""

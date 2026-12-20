from enum import StrEnum


class AllowReach(StrEnum):
    """Whose calls a standing rule covers: no wider than its author may answer."""

    PERSON = "person"
    """One person's (`AllowRule.owner_id`): the author's own with `approve_own`, a
    teammate's with `approve_team`, anyone's for an administrator."""
    TEAM = "team"
    """Everyone in one team (`AllowRule.team_id`): one of the author's own with
    `approve_team`, any for an administrator."""
    EVERYONE = "everyone"
    """Everyone's: an administrator's only."""

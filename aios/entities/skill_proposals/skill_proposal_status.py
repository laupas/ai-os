from enum import StrEnum


class SkillProposalStatus(StrEnum):
    """Where a skill an agent proposed stands."""

    OPEN = "open"
    """Waiting for an administrator."""
    APPROVED = "approved"
    """Saved, with its grants, in one commit."""
    DECLINED = "declined"
    STALE = "stale"
    """Approved, but the skill or an agent it names changed since it was proposed:
    what was approved is no longer what would be written, so nothing was."""
    EXPIRED = "expired"
    """Nobody answered within `skill_proposals.max_age_days`."""

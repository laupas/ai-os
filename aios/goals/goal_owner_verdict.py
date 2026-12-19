from enum import StrEnum


class GoalOwnerVerdict(StrEnum):
    """Whether someone may give a new goal to whom it names."""

    FREE = "free"
    """Themselves, a team of theirs, or people who may be messaged unasked."""
    ASK = "ask"
    """Somebody else: only with an approver's yes, as a message to them would be."""
    REFUSED = "refused"
    """Nobody by that name."""

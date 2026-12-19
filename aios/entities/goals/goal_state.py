from enum import StrEnum


class GoalState(StrEnum):
    """Where a goal stands; the columns of the Goals board."""

    OPEN = "open"
    """Taken on, nothing done yet."""
    WORKING = "working"
    """Somebody (a person or an agent) is on it."""
    WAITING = "waiting"
    """Waiting on someone or something (`Goal.waiting_on`); checked again when the
    expected date passes."""
    DONE = "done"
    """Reached: ended, no more follow-ups."""
    DROPPED = "dropped"
    """Given up: ended, no more follow-ups."""

    @property
    def ended(self) -> bool:
        return self in (GoalState.DONE, GoalState.DROPPED)

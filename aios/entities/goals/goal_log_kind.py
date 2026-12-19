from enum import StrEnum


class GoalLogKind(StrEnum):
    """What a line of a goal's log records."""

    CREATED = "created"
    NOTE = "note"
    """Something that happened, in words."""
    STATE = "state"
    """The state changed."""
    NEXT_STEP = "next_step"
    """The next steps changed."""
    WAITING = "waiting"
    """What it waits for, or when, changed."""
    CHANGED = "changed"
    """Its title, description of done, due date, owner or agent changed."""
    ATTACHED = "attached"
    """A conversation was attached to it, or detached."""
    CHECK = "check"
    """A follow-up check started."""
    OVERDUE = "overdue"
    """Its owner was told that it is overdue."""

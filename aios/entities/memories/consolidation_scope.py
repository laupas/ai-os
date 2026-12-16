from enum import StrEnum


class ConsolidationScope(StrEnum):
    """Whose memory a change touches, which decides who may say yes to it."""

    OWN = "own"
    """The pass's user's own: they decide, or it applies at once if they opted in."""
    TEAM = "team"
    """Shared with a team: asked like an agent's write to it."""
    EVERYONE = "everyone"
    """Shared with every user: asked like an agent's write to it."""

from enum import StrEnum


class ConsolidationStatus(StrEnum):
    """Where one proposed change stands."""

    APPLIED = "applied"
    """Applied by the pass itself: the user's own memory, and they opted in."""
    PENDING = "pending"
    """Waiting for the user (their own memory) or an approver (a shared one)."""
    ACCEPTED = "accepted"
    """Applied once someone said yes."""
    REJECTED = "rejected"
    EXPIRED = "expired"
    """Nobody decided within `keep_days`."""
    UNDONE = "undone"
    """Applied, then reversed from the kept versions."""
    OUTDATED = "outdated"
    """A memory it touches changed after the proposal, so it was not applied."""
    DROPPED = "dropped"
    """Never applicable: it held a credential, named a memory the user cannot see, or
    repeated one that exists. Its text is not kept."""

    @property
    def applied(self) -> bool:
        return self in (ConsolidationStatus.APPLIED, ConsolidationStatus.ACCEPTED)

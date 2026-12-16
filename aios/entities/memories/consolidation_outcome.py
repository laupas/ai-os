from enum import StrEnum


class ConsolidationOutcome(StrEnum):
    """How one user's pass ended."""

    CHANGED = "changed"
    """It proposed or made at least one change."""
    NOTHING = "nothing"
    """It read new conversations and found nothing worth changing."""
    SKIPPED = "skipped"
    """No new conversation since the last pass: no turn, no cost."""
    FAILED = "failed"

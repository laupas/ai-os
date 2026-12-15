from enum import StrEnum


class UnknownSenders(StrEnum):
    """What happens to a mail ai-os does not take: never an answer either way."""

    HOLD = "hold"
    """Kept for an administrator, who may release or delete it."""
    REFUSE = "refuse"
    """Dropped and logged."""

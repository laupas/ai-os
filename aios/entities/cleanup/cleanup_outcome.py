from datetime import datetime

from pydantic import BaseModel


class CleanupOutcome(BaseModel):
    """What one run of the data cleanup did."""

    ran_at: datetime
    removed: dict[str, int | None] = {}
    """By kind (`CleanupConfig` field): how many were deleted; `None` where the kind
    was cleaned but cannot count (usage months)."""
    errors: dict[str, str] = {}
    """By kind: why it could not be cleaned."""

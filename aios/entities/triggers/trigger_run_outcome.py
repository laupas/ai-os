from enum import StrEnum


class TriggerRunOutcome(StrEnum):
    """How a trigger's run ended."""

    QUIET = "quiet"
    """Nothing to report: no message, and no conversation kept."""
    REPORTED = "reported"
    """It made a conversation (or started a workflow run) that reached its user."""
    SKIPPED = "skipped"
    """Not run: held back before it started, e.g. by a budget that is used up."""
    FAILED = "failed"
    """It did not do its job: an error, a timeout, a user who cannot be reached."""

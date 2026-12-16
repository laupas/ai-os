from enum import StrEnum


class RunStatus(StrEnum):
    RUNNING = "running"
    WAITING = "waiting"
    """Waiting for a person's answer."""
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"
    """Stopped in the console, or a question answered No."""
    SKIPPED = "skipped"
    """Never started: held back, e.g. by a budget that is used up."""

    @property
    def finished(self) -> bool:
        return self in {RunStatus.DONE, RunStatus.FAILED, RunStatus.CANCELLED, RunStatus.SKIPPED}

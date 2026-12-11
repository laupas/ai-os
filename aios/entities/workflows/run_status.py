from enum import StrEnum


class RunStatus(StrEnum):
    RUNNING = "running"
    WAITING = "waiting"
    """Waiting for a person's answer."""
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"
    """Stopped in the console, or a question answered No."""

    @property
    def finished(self) -> bool:
        return self in {RunStatus.DONE, RunStatus.FAILED, RunStatus.CANCELLED}

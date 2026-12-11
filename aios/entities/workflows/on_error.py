from enum import StrEnum


class OnError(StrEnum):
    """What a failed step (after its retries) does to its run."""

    FAIL = "fail"
    """The run fails."""
    CONTINUE = "continue"
    """The run goes on; the step's output is empty."""

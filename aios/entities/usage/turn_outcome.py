from enum import StrEnum


class TurnOutcome(StrEnum):
    OK = "ok"
    ERROR = "error"
    TIMEOUT = "timeout"
    STOPPED = "stopped"
    """The user pressed Stop."""

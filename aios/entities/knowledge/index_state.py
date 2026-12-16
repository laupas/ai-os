from enum import StrEnum


class IndexState(StrEnum):
    """Where a collection's index stands."""

    NEVER = "never"
    INDEXING = "indexing"
    READY = "ready"
    FAILED = "failed"

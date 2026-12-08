from enum import StrEnum


class DataAccess(StrEnum):
    """How far an agent may reach into a collection through the data tools: set as
    `data:<collection>` in `permissions`, globally in aios.yaml or for one agent. A
    collection aios.yaml does not name is `none` for every agent."""

    NONE = "none"
    READ = "read"
    ASK = "ask"
    """Read, and write after a person said yes."""
    WRITE = "write"
    """Read and write; ai-os still asks where the collection says so (a document
    shared with others, a collection whose writes always ask)."""

    @property
    def rank(self) -> int:
        return list(DataAccess).index(self)

    def allows_read(self) -> bool:
        return self is not DataAccess.NONE

    def allows_write(self) -> bool:
        return self in (DataAccess.ASK, DataAccess.WRITE)

from abc import ABC, abstractmethod
from datetime import datetime


class CleanupPart(ABC):
    """Deletes one kind of data older than a moment. `key` is its field in
    `CleanupConfig`, which holds its number of days."""

    key: str

    @abstractmethod
    async def clean(self, before: datetime) -> int | None:
        """Deletes what is older than `before`; returns how many, or `None` if it
        cannot tell."""

from pydantic import BaseModel


class SyncResult(BaseModel):
    """What one sync did."""

    added: int = 0
    changed: int = 0
    removed: int = 0
    unchanged: int = 0
    skipped: list[str] = []
    """Files left out, each with why (too large, a kind that cannot be fetched)."""
    errors: list[str] = []
    """Files that could not be fetched, each with why; the next run tries again."""

    def summary(self) -> str:
        parts = [
            f"{self.added} added",
            f"{self.changed} changed",
            f"{self.removed} removed",
            f"{self.unchanged} unchanged",
        ]
        if self.skipped:
            parts.append(f"{len(self.skipped)} left out")
        if self.errors:
            parts.append(f"{len(self.errors)} failed")
        return ", ".join(parts)

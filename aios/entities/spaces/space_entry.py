from datetime import datetime

from pydantic import BaseModel


class SpaceEntry(BaseModel):
    """A file or folder in a space, as a listing shows it."""

    path: str
    """Relative to the space, `/`-separated."""
    name: str
    folder: bool = False
    size: int = 0
    updated_at: datetime
    updated_by: str | None = None
    agent: str | None = None
    ai_generated: bool = False

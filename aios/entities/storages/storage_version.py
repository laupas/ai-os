from datetime import datetime

from pydantic import BaseModel


class StorageVersion(BaseModel):
    """An earlier state of a file, kept when it was replaced or deleted."""

    id: str
    size: int
    saved_at: datetime

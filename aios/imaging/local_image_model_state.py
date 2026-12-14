from typing import Literal

from pydantic import BaseModel


class LocalImageModelState(BaseModel):
    """Where a local image model stands: for Settings → Images."""

    name: str
    size_mb: int
    note: str
    licence: str
    state: Literal["missing", "downloading", "ready", "failed"]
    downloaded_mb: int = 0
    error: str | None = None

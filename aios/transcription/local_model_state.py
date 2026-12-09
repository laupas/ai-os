from typing import Literal

from pydantic import BaseModel


class LocalModelState(BaseModel):
    """Where a local model stands: for Settings → Voice."""

    name: str
    size_mb: int
    note: str
    state: Literal["missing", "downloading", "ready", "failed"]
    downloaded_mb: int = 0
    error: str | None = None

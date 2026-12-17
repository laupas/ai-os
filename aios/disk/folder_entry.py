from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class FolderEntry(BaseModel):
    """One entry of a folder, as Settings → Folders shows it: never its contents."""

    name: str
    kind: Literal["folder", "file", "link"]
    size: int
    """In bytes; a folder's is everything under it, links not followed."""
    files: int
    """Files under a folder; 1 for a file, 0 for a link."""
    modified: datetime | None

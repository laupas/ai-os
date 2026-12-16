from typing import Literal

from pydantic import BaseModel, Field


class PathSource(BaseModel):
    """A folder mounted into ai-os's container, read where it is. Never the data
    dir, ai-os's code or a system folder (`FileRootGuard`), and nothing a symbolic
    link inside it points to outside it."""

    type: Literal["path"] = "path"
    path: str
    """Absolute path inside the container."""
    include: list[str] = Field(default_factory=lambda: ["**/*"])
    """Glob patterns relative to `path` (`**` for any folders); a file must match
    one, and be of a kind ai-os can read."""
    link_base: str | None = None
    """Where people find the same files (a SharePoint library): a passage's link is
    this plus the file's path below `path`. None: passages carry no link."""

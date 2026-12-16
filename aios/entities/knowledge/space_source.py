from typing import Literal

from pydantic import BaseModel, Field


class SpaceSource(BaseModel):
    """A space, or a folder in one: the files people upload and agents save there
    are indexed, again whenever they change. The collection may be available to no
    one the space is not available to."""

    type: Literal["space"] = "space"
    space: str
    folder: str = ""
    """A folder inside the space; empty: all of it."""
    include: list[str] = Field(default_factory=lambda: ["**/*"])
    """Glob patterns relative to the folder (`**` for any folders); a file must
    match one, and be of a kind ai-os can read."""
    link_base: str | None = None
    """Where people find the masters of these files (a SharePoint library): a
    passage's link is this plus the file's path below the folder. None: the file in
    the console's Files page."""

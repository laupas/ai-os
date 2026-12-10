from pydantic import BaseModel


class LatestRelease(BaseModel):
    """The newest version a repository offers."""

    version: str
    notes: str | None = None
    url: str | None = None

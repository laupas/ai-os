from pydantic import BaseModel


class IndexedDocument(BaseModel):
    """A document as the index remembers it: enough to tell next time whether it
    changed (size and time first, the hash when they differ)."""

    key: str
    name: str
    link: str | None = None
    size: int
    mtime_ns: int
    sha256: str
    chunks: int = 0
    error: str | None = None
    """Why it could not be read; it is tried again only once it changes."""

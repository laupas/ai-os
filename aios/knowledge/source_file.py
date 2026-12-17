from pathlib import Path

from pydantic import BaseModel


class SourceFile(BaseModel):
    """A document a source offers for indexing, before it is read."""

    key: str
    """Unique in the collection and stable across runs: the source and the path in it."""
    name: str
    """What a citation calls it: the file's path inside its source."""
    path: Path
    size: int
    mtime_ns: int
    link: str | None = None

from pydantic import BaseModel


class StoredChunk(BaseModel):
    """A passage as the index holds it, with what its citation needs."""

    id: int
    document: str
    name: str
    link: str | None = None
    page: int | None = None
    section: str | None = None
    text: str

from pydantic import BaseModel


class Chunk(BaseModel):
    """A passage as it is indexed and found: short enough for one embedding, inside
    one page or section, so its citation is exact."""

    text: str
    page: int | None = None
    section: str | None = None

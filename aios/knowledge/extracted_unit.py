from pydantic import BaseModel


class ExtractedUnit(BaseModel):
    """A piece of a document a citation can point to: a PDF's page, or the text
    under one heading."""

    text: str
    page: int | None = None
    section: str | None = None

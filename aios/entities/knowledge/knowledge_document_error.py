from pydantic import BaseModel


class KnowledgeDocumentError(BaseModel):
    """A file the last indexing run could not read; the others are indexed."""

    document: str
    error: str

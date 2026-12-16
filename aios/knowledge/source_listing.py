from pydantic import BaseModel

from aios.entities.knowledge.knowledge_document_error import KnowledgeDocumentError
from aios.knowledge.source_file import SourceFile


class SourceListing(BaseModel):
    """What a source offers, and what it had to leave out and why."""

    prefix: str = ""
    """What its files' keys start with (`KnowledgeSources.prefix`)."""
    files: list[SourceFile] = []
    errors: list[KnowledgeDocumentError] = []
    failed: bool = False
    """The source could not be read at all: what it indexed before is kept, not
    removed as if its files were gone."""

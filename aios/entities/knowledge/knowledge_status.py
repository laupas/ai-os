from datetime import datetime

from pydantic import BaseModel

from aios.entities.knowledge.index_state import IndexState
from aios.entities.knowledge.knowledge_document_error import KnowledgeDocumentError


class KnowledgeStatus(BaseModel):
    """A collection's index as the console shows it. Runtime state, in
    `<data>/knowledge/<id>/status.json`, never in the configuration repository."""

    state: IndexState = IndexState.NEVER
    documents: int = 0
    chunks: int = 0
    processed: int = 0
    """While indexing: files looked at so far, of `total`."""
    total: int = 0
    last_run_at: datetime | None = None
    """When the last run ended; the next scheduled one is the first cron slot after."""
    duration_seconds: float | None = None
    changed: int = 0
    """Files the last run (re)indexed or removed; the others were unchanged."""
    model: str | None = None
    """The embedding model the index was made with; None: keyword search only."""
    error: str | None = None
    """Why the whole run failed, or why it searches by keyword only."""
    errors: list[KnowledgeDocumentError] = []

from pydantic import BaseModel

from aios.knowledge.stored_chunk import StoredChunk


class SearchHit(BaseModel):
    """A passage found, with how it was found."""

    chunk: StoredChunk
    score: float
    """Reciprocal-rank fusion of both rankings; only its order means anything."""
    by_keyword: bool = False
    by_meaning: bool = False

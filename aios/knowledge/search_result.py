from pydantic import BaseModel

from aios.knowledge.search_hit import SearchHit


class SearchResult(BaseModel):
    hits: list[SearchHit] = []
    keyword_only: str | None = None
    """Why the search could not compare meanings and matched words only."""

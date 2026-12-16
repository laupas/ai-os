from pydantic import BaseModel

from aios.knowledge.search_hit import SearchHit


class SearchResult(BaseModel):
    hits: list[SearchHit] = []
    keyword_only: str | None = None
    """Why the search could not compare meanings and matched words only."""
    reranked: bool = False
    """Claude put the passages in order (Settings → Knowledge)."""
    rerank_usd: float = 0.0
    """What re-ranking cost, for the turn's usage."""
    rerank_error: str | None = None
    """Why re-ranking was chosen but failed; the search's own order was kept."""

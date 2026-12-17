import asyncio
import logging

from aios.knowledge.embedder import Embedder
from aios.knowledge.fts_query import FtsQuery
from aios.knowledge.knowledge_index import KnowledgeIndex
from aios.knowledge.knowledge_paths import KnowledgePaths
from aios.knowledge.numpy_vector_index import NumpyVectorIndex
from aios.knowledge.reranker import Reranker
from aios.knowledge.search_hit import SearchHit
from aios.knowledge.search_result import SearchResult

log = logging.getLogger(__name__)

CANDIDATES = 50
RRF_K = 60
RERANK_POOL = 20


class KnowledgeSearch:
    """Hybrid search in one collection: keywords (FTS5, BM25) and meaning (the
    query's vector against the passages'), fused by reciprocal rank (k=60), which
    needs no weights tuned. Keywords find a document number or an exact term,
    meaning finds a question worded differently from the text.

    The vectors are loaded once per collection and kept until its index file
    changes. Without an embedder, or with an index made by another model, it
    matches keywords only and says so.

    With a reranker on, the best 20 of the fusion go to it and the best `limit` of
    its order are answered: a model reading question and passage together judges
    better than either ranking. Should it fail, the fusion's order stands."""

    def __init__(
        self, paths: KnowledgePaths, embedder: Embedder, reranker: Reranker | None = None
    ) -> None:
        self._paths = paths
        self._embedder = embedder
        self._reranker = reranker
        self._cache: dict[str, tuple[tuple[int, int], str | None, NumpyVectorIndex]] = {}
        self._lock = asyncio.Lock()

    async def search(self, collection: str, query: str, limit: int = 6) -> SearchResult:
        index = KnowledgeIndex(self._paths.index(collection))
        if not index.exists or not query.strip():
            return SearchResult()
        keyword = await asyncio.to_thread(index.keyword, FtsQuery.of(query), CANDIDATES)
        meaning: list[int] = []
        model, vectors = await self._vectors(collection, index)
        reason = None
        if model is None:
            reason = "the index has no vectors (no embedding model when it was made)"
        elif model != self._embedder.model_id() or not self._embedder.is_available():
            reason = "the embedding model changed or is not available; reindex"
        else:
            try:
                vector = await self._embedder.query(query)
                meaning = [i for i, _ in vectors.nearest(vector, CANDIDATES)]
            except Exception as exc:  # noqa: BLE001 - keywords still answer
                log.warning("knowledge search in %s: embedding failed: %s", collection, exc)
                reason = f"the embedding service failed: {exc}"
        scores: dict[int, float] = {}
        for ranking in (keyword, meaning):
            for rank, chunk_id in enumerate(ranking):
                scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (RRF_K + rank + 1)
        rerank = self._reranker is not None and self._reranker.is_on()
        best = sorted(scores, key=lambda i: -scores[i])[
            : max(limit, RERANK_POOL) if rerank else limit
        ]
        chunks = await asyncio.to_thread(index.chunks, best)
        extra: dict = {}
        if rerank and len(chunks) > 1:
            chunks, extra = await self._reranked(collection, query, chunks)
        chunks = chunks[:limit]
        hits = [
            SearchHit(
                chunk=c,
                score=scores[c.id],
                by_keyword=c.id in keyword,
                by_meaning=c.id in meaning,
            )
            for c in chunks
        ]
        return SearchResult(hits=hits, keyword_only=reason, **extra)

    async def _reranked(self, collection: str, query: str, chunks: list) -> tuple[list, dict]:
        assert self._reranker is not None
        try:
            outcome = await self._reranker.rerank(query, [c.text for c in chunks])
        except Exception as exc:  # noqa: BLE001 - the fusion's order still answers
            log.warning("knowledge search in %s: re-ranking failed: %s", collection, exc)
            return chunks, {"rerank_error": str(exc)[:300] or type(exc).__name__}
        return [chunks[i] for i in outcome.order], {"reranked": True, "rerank_usd": outcome.usd}

    def forget(self, collection: str) -> None:
        self._cache.pop(collection, None)

    async def _vectors(
        self, collection: str, index: KnowledgeIndex
    ) -> tuple[str | None, NumpyVectorIndex]:
        path = self._paths.index(collection)
        stat = path.stat()
        stamp = (stat.st_mtime_ns, stat.st_size)
        async with self._lock:
            cached = self._cache.get(collection)
            if cached is None or cached[0] != stamp:
                model = await asyncio.to_thread(index.model)
                ids, matrix = await asyncio.to_thread(index.vectors)
                cached = (stamp, model, NumpyVectorIndex(ids, matrix))
                self._cache[collection] = cached
            return cached[1], cached[2]

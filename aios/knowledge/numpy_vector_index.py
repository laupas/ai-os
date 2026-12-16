import numpy as np

from aios.knowledge.vector_index import VectorIndex


class NumpyVectorIndex(VectorIndex):
    """Exact search: one matrix product over every passage. 50,000 passages of 384
    dimensions are 77 MB and a few milliseconds, which is what a collection of
    documents comes to; sqlite-vec's `vec0` scans the same way."""

    def __init__(self, ids: np.ndarray, vectors: np.ndarray) -> None:
        self._ids = ids
        self._vectors = vectors

    @property
    def dimensions(self) -> int:
        return int(self._vectors.shape[1]) if self._vectors.ndim == 2 and len(self._ids) else 0

    def nearest(self, query: np.ndarray, limit: int) -> list[tuple[int, float]]:
        if not len(self._ids) or query.shape[-1] != self.dimensions:
            return []
        scores = self._vectors @ query.astype(np.float32)
        count = min(limit, len(scores))
        best = np.argpartition(-scores, count - 1)[:count]
        best = best[np.argsort(-scores[best])]
        return [(int(self._ids[i]), float(scores[i])) for i in best]

from abc import ABC, abstractmethod

import numpy as np


class VectorIndex(ABC):
    """The passages nearest to a query vector. The interface lets an approximate
    index (sqlite-vec, HNSW) replace the exact one should collections grow to
    millions of passages."""

    @abstractmethod
    def nearest(self, query: np.ndarray, limit: int) -> list[tuple[int, float]]:
        """Passage ids with their cosine similarity, nearest first."""

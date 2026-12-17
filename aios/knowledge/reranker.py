from abc import ABC, abstractmethod

from aios.knowledge.rerank_outcome import RerankOutcome


class Reranker(ABC):
    """Puts the passages a search found in a better order for the question, after
    keywords and meaning have picked them."""

    @abstractmethod
    def is_on(self) -> bool:
        """Chosen in Settings → Knowledge, and able to run."""

    @abstractmethod
    async def rerank(self, query: str, passages: list[str]) -> RerankOutcome:
        """The passages' indexes, best first, all of them; raises when it fails, and
        the search then keeps its own order."""

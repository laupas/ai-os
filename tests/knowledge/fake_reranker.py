from aios.knowledge.rerank_outcome import RerankOutcome
from aios.knowledge.reranker import Reranker


class FakeReranker(Reranker):
    """Puts first the passages containing `prefer`; records what it was given."""

    def __init__(self, prefer: str = "", on: bool = True, usd: float = 0.002) -> None:
        self.prefer = prefer
        self.on = on
        self.usd = usd
        self.fail = False
        self.given: list[str] = []

    def is_on(self) -> bool:
        return self.on

    async def rerank(self, query: str, passages: list[str]) -> RerankOutcome:
        self.given = passages
        if self.fail:
            raise RuntimeError("the model is overloaded")
        first = [i for i, p in enumerate(passages) if self.prefer and self.prefer in p]
        rest = [i for i in range(len(passages)) if i not in first]
        return RerankOutcome(order=first + rest, usd=self.usd)

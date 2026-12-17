import numpy as np

from aios.knowledge.embedder import Embedder
from aios.knowledge.embedding_provider import EmbeddingProvider
from aios.knowledge.knowledge_settings import KnowledgeSettings


class SelectedEmbedder(Embedder):
    """The embedder Settings → Knowledge chose, asked anew for every call."""

    def __init__(
        self,
        settings: KnowledgeSettings,
        local: Embedder,
        openai: Embedder,
        azure: Embedder,
        voyage: Embedder,
    ) -> None:
        self._settings = settings
        self._by_provider = {
            EmbeddingProvider.LOCAL: local,
            EmbeddingProvider.OPENAI: openai,
            EmbeddingProvider.AZURE: azure,
            EmbeddingProvider.VOYAGE: voyage,
        }

    def current(self) -> Embedder:
        return self._by_provider[self._settings.provider()]

    def model_id(self) -> str:
        return self.current().model_id()

    def is_available(self) -> bool:
        return self.current().is_available()

    async def passages(self, texts: list[str]) -> np.ndarray:
        return await self.current().passages(texts)

    async def query(self, text: str) -> np.ndarray:
        return await self.current().query(text)

import numpy as np

from aios.knowledge.embedder import Embedder
from aios.knowledge.embedding_api import EmbeddingApi
from aios.knowledge.knowledge_settings import KnowledgeSettings

URL = "https://api.voyageai.com/v1/embeddings"


class VoyageEmbedder(Embedder):
    """Voyage AI's embeddings API, the embedding service Anthropic recommends
    (Claude itself makes no embeddings). Passages and queries are marked as such
    (`input_type`), which Voyage's models are trained for. Off without a key. Every
    passage indexed is sent there."""

    def __init__(self, settings: KnowledgeSettings) -> None:
        self._settings = settings

    def model_id(self) -> str:
        return f"voyage:{self._settings.voyage_model()}"

    def is_available(self) -> bool:
        return bool(self._settings.voyage_key())

    async def passages(self, texts: list[str]) -> np.ndarray:
        return await self._embed(texts, "document")

    async def query(self, text: str) -> np.ndarray:
        return (await self._embed([text], "query"))[0]

    async def _embed(self, texts: list[str], kind: str) -> np.ndarray:
        return await EmbeddingApi.embed(
            URL,
            {"Authorization": f"Bearer {self._settings.voyage_key()}"},
            self._settings.voyage_model(),
            texts,
            {"input_type": kind},
        )

import numpy as np

from aios.knowledge.embedder import Embedder
from aios.knowledge.embedding_api import EmbeddingApi
from aios.knowledge.knowledge_settings import KnowledgeSettings

URL = "https://api.openai.com/v1/embeddings"


class OpenAiEmbedder(Embedder):
    """OpenAI's embeddings API. Off without a key. Every passage indexed is sent there."""

    def __init__(self, settings: KnowledgeSettings) -> None:
        self._settings = settings

    def model_id(self) -> str:
        return f"openai:{self._settings.openai_model()}"

    def is_available(self) -> bool:
        return bool(self._settings.openai_key())

    async def passages(self, texts: list[str]) -> np.ndarray:
        return await EmbeddingApi.embed(URL, self._headers(), self._settings.openai_model(), texts)

    async def query(self, text: str) -> np.ndarray:
        return (await self.passages([text]))[0]

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._settings.openai_key()}"}

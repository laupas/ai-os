import numpy as np

from aios.knowledge.embedder import Embedder
from aios.knowledge.embedding_api import EmbeddingApi
from aios.knowledge.knowledge_settings import KnowledgeSettings


class AzureOpenAiEmbedder(Embedder):
    """An embedding model deployed in Azure OpenAI, through its v1 API: the
    deployment's name goes where OpenAI has the model. Off until endpoint, key and
    deployment are set. Every passage indexed is sent there."""

    def __init__(self, settings: KnowledgeSettings) -> None:
        self._settings = settings

    def model_id(self) -> str:
        return f"azure:{self._settings.azure_deployment()}"

    def is_available(self) -> bool:
        s = self._settings
        return bool(s.azure_endpoint() and s.azure_key() and s.azure_deployment())

    async def passages(self, texts: list[str]) -> np.ndarray:
        s = self._settings
        return await EmbeddingApi.embed(
            f"{s.azure_endpoint()}/openai/v1/embeddings",
            {"api-key": s.azure_key() or ""},
            s.azure_deployment() or "",
            texts,
        )

    async def query(self, text: str) -> np.ndarray:
        return (await self.passages([text]))[0]

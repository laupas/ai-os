import asyncio

import numpy as np

from aios.knowledge.embedder import Embedder
from aios.knowledge.embedding_models import EmbeddingModels
from aios.knowledge.knowledge_settings import KnowledgeSettings
from aios.knowledge.onnx_encoder import OnnxEncoder


class LocalEmbedder(Embedder):
    """The model chosen in Settings → Knowledge, run inside the container. Loaded
    on first use and kept until another one is chosen or it is deleted."""

    def __init__(self, settings: KnowledgeSettings, models: EmbeddingModels) -> None:
        self._settings = settings
        self._models = models
        self._lock = asyncio.Lock()
        self._loaded: tuple[str, OnnxEncoder] | None = None

    def model_id(self) -> str:
        return f"local:{self._settings.local_model()}"

    def is_available(self) -> bool:
        return self._models.is_ready(self._settings.local_model())

    async def passages(self, texts: list[str]) -> np.ndarray:
        name = self._settings.local_model()
        prefix = self._models.spec(name).passage_prefix
        encoder = await self._encoder(name)
        return await asyncio.to_thread(encoder.encode, [prefix + t for t in texts])

    async def query(self, text: str) -> np.ndarray:
        name = self._settings.local_model()
        prefix = self._models.spec(name).query_prefix
        encoder = await self._encoder(name)
        return (await asyncio.to_thread(encoder.encode, [prefix + text]))[0]

    def unload(self) -> None:
        self._loaded = None

    async def _encoder(self, name: str) -> OnnxEncoder:
        async with self._lock:
            if self._loaded is None or self._loaded[0] != name:
                spec = self._models.spec(name)
                encoder = await asyncio.to_thread(OnnxEncoder, spec, self._models.path_of(name))
                self._loaded = (name, encoder)
            return self._loaded[1]

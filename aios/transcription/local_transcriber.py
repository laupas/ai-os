import asyncio
from typing import Any

from aios.transcription.local_models import LocalModels
from aios.transcription.transcriber import Transcriber
from aios.transcription.transcription_settings import TranscriptionSettings
from aios.transcription.whisper_engine import WhisperEngine


class LocalTranscriber(Transcriber):
    """Whisper inside the container, with the model chosen in Settings → Voice. Off
    until that model is downloaded. One recording at a time: each takes the CPU. The
    model stays loaded after the first recording, until another is chosen or it is
    deleted."""

    def __init__(
        self,
        settings: TranscriptionSettings,
        models: LocalModels,
        engine: WhisperEngine | None = None,
    ) -> None:
        self._settings = settings
        self._models = models
        self._engine = engine or WhisperEngine()
        self._lock = asyncio.Lock()
        self._loaded: tuple[str, Any] | None = None

    def is_available(self) -> bool:
        return self._models.is_ready(self._settings.local_model())

    async def transcribe(self, audio: bytes, filename: str, language: str | None = None) -> str:
        name = self._settings.local_model()
        if not self._models.is_ready(name):
            raise RuntimeError(f"the local model {name} is not downloaded")
        async with self._lock:
            model = await self._model(name)
            language = language or self._settings.language()
            return await asyncio.to_thread(self._engine.run, model, audio, language)

    def unload(self) -> None:
        self._loaded = None

    async def _model(self, name: str) -> Any:
        if self._loaded is None or self._loaded[0] != name:
            self._loaded = None  # the old one goes before the new one takes memory
            path = self._models.path_of(name)
            self._loaded = (name, await asyncio.to_thread(self._engine.load, path))
        return self._loaded[1]

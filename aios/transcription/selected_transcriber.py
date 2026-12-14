from aios.transcription.transcriber import Transcriber
from aios.transcription.transcription_provider import TranscriptionProvider
from aios.transcription.transcription_settings import TranscriptionSettings


class SelectedTranscriber(Transcriber):
    """The transcriber Settings → Voice chose, asked anew for every recording."""

    def __init__(
        self,
        settings: TranscriptionSettings,
        local: Transcriber,
        openai: Transcriber,
        azure: Transcriber,
    ) -> None:
        self._settings = settings
        self._by_provider = {
            TranscriptionProvider.LOCAL: local,
            TranscriptionProvider.OPENAI: openai,
            TranscriptionProvider.AZURE: azure,
        }

    def current(self) -> Transcriber:
        return self._by_provider[self._settings.provider()]

    def is_available(self) -> bool:
        return self.current().is_available()

    async def transcribe(self, audio: bytes, filename: str, language: str | None = None) -> str:
        return await self.current().transcribe(audio, filename, language)

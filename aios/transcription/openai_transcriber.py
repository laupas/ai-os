from aios.transcription.transcriber import Transcriber
from aios.transcription.transcription_settings import TranscriptionSettings
from aios.transcription.transcription_upload import TranscriptionUpload

URL = "https://api.openai.com/v1/audio/transcriptions"


class OpenAiTranscriber(Transcriber):
    """OpenAI's transcription API (whisper-1, gpt-4o-transcribe, …). Off without a key."""

    def __init__(self, settings: TranscriptionSettings) -> None:
        self._settings = settings

    def is_available(self) -> bool:
        return bool(self._settings.openai_key())

    async def transcribe(self, audio: bytes, filename: str, language: str | None = None) -> str:
        headers = {"Authorization": f"Bearer {self._settings.openai_key()}"}
        return await TranscriptionUpload.send(
            URL,
            headers,
            self._settings.openai_model(),
            language or self._settings.language(),
            audio,
            filename,
        )

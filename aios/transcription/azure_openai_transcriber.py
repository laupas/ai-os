from aios.transcription.transcriber import Transcriber
from aios.transcription.transcription_settings import TranscriptionSettings
from aios.transcription.transcription_upload import TranscriptionUpload


class AzureOpenAiTranscriber(Transcriber):
    """A transcription model deployed in Azure OpenAI, through its v1 API (no API
    version to keep up with): the deployment's name goes where OpenAI has the model.
    Off until endpoint, key and deployment are set."""

    def __init__(self, settings: TranscriptionSettings) -> None:
        self._settings = settings

    def is_available(self) -> bool:
        s = self._settings
        return bool(s.azure_endpoint() and s.azure_key() and s.azure_deployment())

    async def transcribe(self, audio: bytes, filename: str, language: str | None = None) -> str:
        s = self._settings
        url = f"{s.azure_endpoint()}/openai/v1/audio/transcriptions"
        return await TranscriptionUpload.send(
            url,
            {"api-key": s.azure_key() or ""},
            s.azure_deployment() or "",
            language or s.language(),
            audio,
            filename,
        )

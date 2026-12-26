from aios.synthesis.speech_settings import SpeechSettings
from aios.synthesis.speech_upload import SpeechUpload
from aios.synthesis.synthesizer import Synthesizer


class AzureOpenAiSynthesizer(Synthesizer):
    """A text-to-speech model deployed in Azure OpenAI, through its v1 API (no API
    version to keep up with): the deployment's name goes where OpenAI has the model.
    Off until endpoint, key and deployment are set."""

    def __init__(self, settings: SpeechSettings) -> None:
        self._settings = settings

    def is_available(self) -> bool:
        s = self._settings
        return bool(s.azure_endpoint() and s.azure_key() and s.azure_deployment())

    async def synthesize(self, text: str, voice: str) -> bytes:
        s = self._settings
        url = f"{s.azure_endpoint()}/openai/v1/audio/speech"
        return await SpeechUpload.send(
            url, {"api-key": s.azure_key() or ""}, s.azure_deployment() or "", voice, text
        )

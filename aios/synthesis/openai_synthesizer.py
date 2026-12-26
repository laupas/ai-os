from aios.synthesis.speech_settings import SpeechSettings
from aios.synthesis.speech_upload import SpeechUpload
from aios.synthesis.synthesizer import Synthesizer

URL = "https://api.openai.com/v1/audio/speech"


class OpenAiSynthesizer(Synthesizer):
    """OpenAI's text-to-speech API (gpt-4o-mini-tts, tts-1, …). Off without a key."""

    def __init__(self, settings: SpeechSettings) -> None:
        self._settings = settings

    def is_available(self) -> bool:
        return bool(self._settings.openai_key())

    async def synthesize(self, text: str, voice: str) -> bytes:
        headers = {"Authorization": f"Bearer {self._settings.openai_key()}"}
        return await SpeechUpload.send(URL, headers, self._settings.openai_model(), voice, text)

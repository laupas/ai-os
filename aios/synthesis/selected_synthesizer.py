from aios.synthesis.speech_provider import SpeechProvider
from aios.synthesis.speech_settings import SpeechSettings
from aios.synthesis.speech_voices import SpeechVoices
from aios.synthesis.synthesizer import Synthesizer


class SelectedSynthesizer(Synthesizer):
    """The synthesizer Settings → Speech output chose, asked anew for every reply.
    When the provider is OFF (local transcription, or speech turned off), there is
    no server voice and the browser's own voices read the reply instead."""

    def __init__(self, settings: SpeechSettings, openai: Synthesizer, azure: Synthesizer) -> None:
        self._settings = settings
        self._by_provider = {
            SpeechProvider.OPENAI: openai,
            SpeechProvider.AZURE: azure,
        }

    def current(self) -> Synthesizer | None:
        return self._by_provider.get(self._settings.provider())

    def is_available(self) -> bool:
        current = self.current()
        return current is not None and current.is_available()

    async def synthesize(self, text: str, voice: str) -> bytes:
        current = self.current()
        if current is None:
            raise RuntimeError("no speech provider is set up")
        return await current.synthesize(text, SpeechVoices.clean(voice))

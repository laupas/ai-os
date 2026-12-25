from aios.synthesis.speech_provider import SpeechProvider
from aios.synthesis.speech_voices import SpeechVoices
from aios.transcription.transcription_provider import TranscriptionProvider
from aios.transcription.transcription_settings import TranscriptionSettings
from aios.variables.variable_resolver import VariableResolver


class SpeechSettings:
    """What Settings → Speech output chose, as Variables (keys encrypted), with the
    environment as fallback. Read for every reply spoken, so a change needs no
    restart.

    The account keys are the ones Settings → Voice uses for transcription: one
    OpenAI or Azure OpenAI account serves both ears and voice. The provider follows
    transcription by default (`FOLLOW`); local transcription has no voice, so it
    resolves to `OFF` and the browser's own voices read the reply."""

    PROVIDER = "AIOS_SPEAK_PROVIDER"
    VOICE = "AIOS_SPEAK_VOICE"
    OPENAI_MODEL = "AIOS_SPEAK_OPENAI_MODEL"
    AZURE_DEPLOYMENT = "AIOS_SPEAK_AZURE_DEPLOYMENT"
    OPENAI_KEY = TranscriptionSettings.OPENAI_KEY
    AZURE_ENDPOINT = TranscriptionSettings.AZURE_ENDPOINT
    AZURE_KEY = TranscriptionSettings.AZURE_KEY

    SECRET = {OPENAI_KEY, AZURE_KEY}
    DEFAULT_OPENAI_MODEL = "gpt-4o-mini-tts"

    # How the transcription provider maps to a voice provider when speech follows it.
    _FROM_INPUT = {
        TranscriptionProvider.OPENAI: SpeechProvider.OPENAI,
        TranscriptionProvider.AZURE: SpeechProvider.AZURE,
        TranscriptionProvider.LOCAL: SpeechProvider.OFF,
    }

    def __init__(
        self, resolver: VariableResolver | None, transcription: TranscriptionSettings
    ) -> None:
        self._resolver = resolver
        self._transcription = transcription

    @classmethod
    def names(cls) -> list[str]:
        return [
            cls.PROVIDER,
            cls.VOICE,
            cls.OPENAI_MODEL,
            cls.AZURE_DEPLOYMENT,
            cls.OPENAI_KEY,
            cls.AZURE_ENDPOINT,
            cls.AZURE_KEY,
        ]

    def chosen(self) -> SpeechProvider:
        """What Settings → Speech output has set (FOLLOW when nothing is chosen)."""
        value = (self.value(self.PROVIDER) or "").strip().lower()
        return SpeechProvider(value) if value in set(SpeechProvider) else SpeechProvider.FOLLOW

    def provider(self) -> SpeechProvider:
        """The voice provider in effect: never FOLLOW, which resolves to whatever
        transcription uses (OFF for the local model, which has no voice)."""
        chosen = self.chosen()
        if chosen is SpeechProvider.FOLLOW:
            return self._FROM_INPUT[self._transcription.provider()]
        return chosen

    def voice(self) -> str:
        return SpeechVoices.clean(self.value(self.VOICE))

    def openai_key(self) -> str | None:
        return self.value(self.OPENAI_KEY)

    def openai_model(self) -> str:
        return self.value(self.OPENAI_MODEL) or self.DEFAULT_OPENAI_MODEL

    def azure_endpoint(self) -> str | None:
        endpoint = self.value(self.AZURE_ENDPOINT)
        return endpoint.rstrip("/") if endpoint else None

    def azure_key(self) -> str | None:
        return self.value(self.AZURE_KEY)

    def azure_deployment(self) -> str | None:
        return self.value(self.AZURE_DEPLOYMENT)

    def value(self, name: str) -> str | None:
        value = self._resolver.value_of(name) if self._resolver else None
        return value.strip() if value and value.strip() else None

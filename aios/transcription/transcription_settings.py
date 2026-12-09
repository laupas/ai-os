from aios.transcription.transcription_provider import TranscriptionProvider
from aios.variables.variable_resolver import VariableResolver


class TranscriptionSettings:
    """What Settings → Voice chose, as Variables (keys encrypted), with the
    environment as fallback. Read for every recording: a change needs no restart.

    Without a provider set, an OpenAI key in place means OpenAI (as before there was
    a choice); otherwise the local model."""

    PROVIDER = "AIOS_TRANSCRIBE_PROVIDER"
    LANGUAGE = "AIOS_TRANSCRIBE_LANGUAGE"
    LOCAL_MODEL = "AIOS_TRANSCRIBE_LOCAL_MODEL"
    OPENAI_KEY = "OPENAI_API_KEY"
    OPENAI_MODEL = "AIOS_TRANSCRIBE_OPENAI_MODEL"
    AZURE_ENDPOINT = "AZURE_OPENAI_ENDPOINT"
    AZURE_KEY = "AZURE_OPENAI_API_KEY"
    AZURE_DEPLOYMENT = "AIOS_TRANSCRIBE_AZURE_DEPLOYMENT"

    SECRET = {OPENAI_KEY, AZURE_KEY}
    DEFAULT_LOCAL_MODEL = "small"
    DEFAULT_OPENAI_MODEL = "whisper-1"

    def __init__(self, resolver: VariableResolver | None) -> None:
        self._resolver = resolver

    @classmethod
    def names(cls) -> list[str]:
        return [
            cls.PROVIDER,
            cls.LANGUAGE,
            cls.LOCAL_MODEL,
            cls.OPENAI_KEY,
            cls.OPENAI_MODEL,
            cls.AZURE_ENDPOINT,
            cls.AZURE_KEY,
            cls.AZURE_DEPLOYMENT,
        ]

    def provider(self) -> TranscriptionProvider:
        chosen = (self.value(self.PROVIDER) or "").strip().lower()
        if chosen in set(TranscriptionProvider):
            return TranscriptionProvider(chosen)
        return TranscriptionProvider.OPENAI if self.openai_key() else TranscriptionProvider.LOCAL

    def language(self) -> str | None:
        return self.value(self.LANGUAGE)

    def local_model(self) -> str:
        return self.value(self.LOCAL_MODEL) or self.DEFAULT_LOCAL_MODEL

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

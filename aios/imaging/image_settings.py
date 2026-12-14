from aios.imaging.image_provider import ImageProvider
from aios.imaging.image_quality import ImageQuality
from aios.variables.variable_resolver import VariableResolver


class ImageSettings:
    """What Settings → Images chose, as Variables (keys encrypted), with the
    environment as fallback. Read for every picture: a change needs no restart.

    The keys are the ones Settings → Voice uses: one OpenAI or Azure OpenAI account
    serves both. Without a provider set, an OpenAI key means OpenAI, else a Gemini
    key Gemini, else a complete Azure OpenAI setting Azure, else the local model."""

    PROVIDER = "AIOS_IMAGE_PROVIDER"
    QUALITY = "AIOS_IMAGE_QUALITY"
    LOCAL_MODEL = "AIOS_IMAGE_LOCAL_MODEL"
    OPENAI_KEY = "OPENAI_API_KEY"
    OPENAI_MODEL = "AIOS_IMAGE_OPENAI_MODEL"
    AZURE_ENDPOINT = "AZURE_OPENAI_ENDPOINT"
    AZURE_KEY = "AZURE_OPENAI_API_KEY"
    AZURE_DEPLOYMENT = "AIOS_IMAGE_AZURE_DEPLOYMENT"
    GEMINI_KEY = "GEMINI_API_KEY"
    GEMINI_MODEL = "AIOS_IMAGE_GEMINI_MODEL"

    SECRET = {OPENAI_KEY, AZURE_KEY, GEMINI_KEY}
    DEFAULT_OPENAI_MODEL = "gpt-image-2.6-flare"
    DEFAULT_GEMINI_MODEL = "gemini-nano-banana-3"
    DEFAULT_QUALITY = ImageQuality.MEDIUM
    DEFAULT_LOCAL_MODEL = "sd-turbo"

    def __init__(self, resolver: VariableResolver | None) -> None:
        self._resolver = resolver

    @classmethod
    def names(cls) -> list[str]:
        return [
            cls.PROVIDER,
            cls.QUALITY,
            cls.LOCAL_MODEL,
            cls.OPENAI_KEY,
            cls.OPENAI_MODEL,
            cls.AZURE_ENDPOINT,
            cls.AZURE_KEY,
            cls.AZURE_DEPLOYMENT,
            cls.GEMINI_KEY,
            cls.GEMINI_MODEL,
        ]

    def provider(self) -> ImageProvider:
        chosen = (self.value(self.PROVIDER) or "").strip().lower()
        if chosen in set(ImageProvider):
            return ImageProvider(chosen)
        if self.openai_key():
            return ImageProvider.OPENAI
        if self.gemini_key():
            return ImageProvider.GEMINI
        if self.azure_endpoint() and self.azure_key():
            return ImageProvider.AZURE
        return ImageProvider.LOCAL

    def quality(self) -> ImageQuality:
        chosen = (self.value(self.QUALITY) or "").strip().lower()
        return ImageQuality(chosen) if chosen in set(ImageQuality) else self.DEFAULT_QUALITY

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

    def gemini_key(self) -> str | None:
        return self.value(self.GEMINI_KEY)

    def gemini_model(self) -> str:
        return self.value(self.GEMINI_MODEL) or self.DEFAULT_GEMINI_MODEL

    def value(self, name: str) -> str | None:
        value = self._resolver.value_of(name) if self._resolver else None
        return value.strip() if value and value.strip() else None

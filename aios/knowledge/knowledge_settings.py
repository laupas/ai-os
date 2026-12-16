from aios.knowledge.embedding_provider import EmbeddingProvider
from aios.variables.variable_resolver import VariableResolver


class KnowledgeSettings:
    """What Settings → Knowledge chose, as Variables (keys encrypted), with the
    environment as fallback. Read for every search and indexing run: a change needs
    no restart, though a different model makes every collection index again.

    Without a provider set it is always the local model: unlike Voice, an OpenAI key
    in place does not switch it, since that would send every document to a service
    nobody chose for them. The OpenAI and Azure keys are those Voice and Images use."""

    PROVIDER = "AIOS_KNOWLEDGE_PROVIDER"
    LOCAL_MODEL = "AIOS_KNOWLEDGE_LOCAL_MODEL"
    OPENAI_KEY = "OPENAI_API_KEY"
    OPENAI_MODEL = "AIOS_KNOWLEDGE_OPENAI_MODEL"
    AZURE_ENDPOINT = "AZURE_OPENAI_ENDPOINT"
    AZURE_KEY = "AZURE_OPENAI_API_KEY"
    AZURE_DEPLOYMENT = "AIOS_KNOWLEDGE_AZURE_DEPLOYMENT"

    SECRET = {OPENAI_KEY, AZURE_KEY}
    DEFAULT_LOCAL_MODEL = "multilingual-e5-small"
    DEFAULT_OPENAI_MODEL = "text-embedding-3-small"

    def __init__(self, resolver: VariableResolver | None) -> None:
        self._resolver = resolver

    @classmethod
    def names(cls) -> list[str]:
        return [
            cls.PROVIDER,
            cls.LOCAL_MODEL,
            cls.OPENAI_KEY,
            cls.OPENAI_MODEL,
            cls.AZURE_ENDPOINT,
            cls.AZURE_KEY,
            cls.AZURE_DEPLOYMENT,
        ]

    def provider(self) -> EmbeddingProvider:
        chosen = (self.value(self.PROVIDER) or "").strip().lower()
        if chosen in set(EmbeddingProvider):
            return EmbeddingProvider(chosen)
        return EmbeddingProvider.LOCAL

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

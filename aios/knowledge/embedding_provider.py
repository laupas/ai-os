from enum import StrEnum


class EmbeddingProvider(StrEnum):
    """Who turns passages into vectors for knowledge search. A new one is a value
    here, an `Embedder` and its registration in `SelectedEmbedder`."""

    LOCAL = "local"
    OPENAI = "openai"
    AZURE = "azure"
    VOYAGE = "voyage"

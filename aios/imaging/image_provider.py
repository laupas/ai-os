from enum import StrEnum


class ImageProvider(StrEnum):
    """Who draws the pictures agents ask for (Settings → Images): a small model
    inside the container (`LOCAL`: free and private, but slow on a CPU) or a
    service. Another provider is a value here, an `ImageGenerator` and its
    registration."""

    LOCAL = "local"
    OPENAI = "openai"
    AZURE = "azure"
    GEMINI = "gemini"

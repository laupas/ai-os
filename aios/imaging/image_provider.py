from enum import StrEnum


class ImageProvider(StrEnum):
    """Who draws the pictures agents ask for (Settings → Images). A model inside
    the container is left out on purpose: on a CPU it takes from half a minute to
    several minutes a picture and holds every core meanwhile. Another provider is a
    value here, an `ImageGenerator` and its registration."""

    OPENAI = "openai"
    AZURE = "azure"
    GEMINI = "gemini"

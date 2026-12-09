from enum import StrEnum


class TranscriptionProvider(StrEnum):
    """Who turns speech into text."""

    LOCAL = "local"
    """A Whisper model inside the container, downloaded into the data dir."""
    OPENAI = "openai"
    AZURE = "azure"
    """Azure OpenAI: a transcription model deployed in one's own Azure account."""

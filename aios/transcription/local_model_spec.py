from pydantic import BaseModel


class LocalModelSpec(BaseModel):
    """A Whisper model ai-os offers to download for local transcription."""

    name: str
    repo: str
    """The CTranslate2 conversion on Hugging Face."""
    size_mb: int
    """About what the download takes on disk."""
    note: str

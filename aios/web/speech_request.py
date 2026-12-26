from pydantic import BaseModel


class SpeechRequest(BaseModel):
    """The text to speak and, optionally, the voice to speak it in (a voice the
    service offers; anything else falls back to the default)."""

    text: str
    voice: str | None = None

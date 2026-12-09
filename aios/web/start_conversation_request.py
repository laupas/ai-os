from pydantic import BaseModel, Field, model_validator

from aios.web.image_upload import MAX_IMAGES, ImageUpload


class StartConversationRequest(BaseModel):
    """The first message of a web conversation, and who should answer it."""

    text: str = ""
    agent: str | None = None
    """An agent to talk to directly; None (or the orchestrator) is the usual way."""
    voice: bool = False
    """The text is a transcript, and the reply will be read aloud."""
    images: list[ImageUpload] = Field(default=[], max_length=MAX_IMAGES)

    @model_validator(mode="after")
    def _not_empty(self) -> "StartConversationRequest":
        if not self.text.strip() and not self.images:
            raise ValueError("a message needs text or an image")
        return self

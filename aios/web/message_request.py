from pydantic import BaseModel, Field, model_validator

from aios.web.image_upload import MAX_IMAGES, ImageUpload


class MessageRequest(BaseModel):
    """A chat message written into a web conversation: text, images or both."""

    text: str = ""
    voice: bool = False
    """The text is a transcript, and the reply will be read aloud."""
    images: list[ImageUpload] = Field(default=[], max_length=MAX_IMAGES)

    @model_validator(mode="after")
    def _not_empty(self) -> "MessageRequest":
        if not self.text.strip() and not self.images:
            raise ValueError("a message needs text or an image")
        return self

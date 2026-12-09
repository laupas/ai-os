from typing import Any

from pydantic import BaseModel, Field, model_validator

from aios.web.image_upload import MAX_IMAGES, ImageUpload


class EmbedStartRequest(BaseModel):
    """The first message of an embedded chat's conversation, with the values the
    page around it gave."""

    text: str = ""
    page: dict[str, Any] = {}
    images: list[ImageUpload] = Field(default=[], max_length=MAX_IMAGES)

    @model_validator(mode="after")
    def _not_empty(self) -> "EmbedStartRequest":
        if not self.text.strip() and not self.images:
            raise ValueError("a message needs text or an image")
        return self

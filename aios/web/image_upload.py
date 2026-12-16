import base64
import binascii

from pydantic import BaseModel, Field, field_validator

from aios.conversations.inbound_image import InboundImage

MAX_IMAGES = 10
MAX_MESSAGE_BYTES = 48 * 1024**2
"""A chat message with its images and documents, base64 in JSON: room for one
document of the 32 MB `DocumentKeeper` takes. The browser scales images down
before sending, so a message usually needs far less."""


class ImageUpload(BaseModel):
    """An image sent with a chat message from a browser, base64 encoded. What it
    holds is checked when it is kept (`ImageNormalizer`), not here."""

    data: str = Field(min_length=1)
    name: str = Field(default="image", max_length=200)

    @field_validator("data")
    @classmethod
    def _base64(cls, value: str) -> str:
        value = value.split(",", 1)[1] if value.startswith("data:") else value
        try:
            base64.b64decode(value, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("an image is not valid base64") from exc
        return value

    def inbound(self) -> InboundImage:
        return InboundImage(data=base64.b64decode(self.data), name=self.name)

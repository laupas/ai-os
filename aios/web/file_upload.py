import base64
import binascii

from pydantic import BaseModel, Field, field_validator

from aios.conversations.inbound_file import InboundFile

MAX_FILES = 10


class FileUpload(BaseModel):
    """A document sent with a chat message from a browser (a PDF, an Office or a
    text file), base64 encoded. What it holds is checked when it is kept
    (`DocumentKeeper`), not here: its name and type are only what the browser says."""

    data: str = Field(min_length=1)
    name: str = Field(default="document", max_length=200)

    @field_validator("data")
    @classmethod
    def _base64(cls, value: str) -> str:
        value = value.split(",", 1)[1] if value.startswith("data:") else value
        try:
            base64.b64decode(value, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("a file is not valid base64") from exc
        return value

    def inbound(self) -> InboundFile:
        return InboundFile(data=base64.b64decode(self.data), name=self.name, mime_type="")

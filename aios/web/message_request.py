from pydantic import BaseModel, Field, model_validator

from aios.web.file_upload import MAX_FILES, FileUpload
from aios.web.image_upload import MAX_IMAGES, ImageUpload


class MessageRequest(BaseModel):
    """A chat message written into a web conversation: text, images, documents."""

    text: str = ""
    voice: bool = False
    """The text is a transcript, and the reply will be read aloud."""
    images: list[ImageUpload] = Field(default=[], max_length=MAX_IMAGES)
    files: list[FileUpload] = Field(default=[], max_length=MAX_FILES)
    """Documents: PDFs, Excel, Word, PowerPoint, CSV and text files."""

    @model_validator(mode="after")
    def _not_empty(self) -> "MessageRequest":
        if not self.text.strip() and not self.images and not self.files:
            raise ValueError("a message needs text, an image or a file")
        return self

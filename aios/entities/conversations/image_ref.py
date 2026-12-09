from pydantic import BaseModel


class ImageRef(BaseModel):
    """An image as a message of its conversation points to it (`StoredImage`)."""

    id: str
    mime_type: str
    width: int
    height: int

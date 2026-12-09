from pydantic import BaseModel


class NormalizedImage(BaseModel):
    """An image re-encoded by `ImageNormalizer`."""

    mime_type: str
    data: bytes
    width: int
    height: int

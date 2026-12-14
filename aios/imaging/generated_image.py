from pydantic import BaseModel


class GeneratedImage(BaseModel):
    """A picture an `ImageGenerator` drew, as a PNG file."""

    data: bytes

from pydantic import BaseModel

from aios.imaging.image_quality import ImageQuality
from aios.imaging.image_shape import ImageShape


class ImageRequest(BaseModel):
    """A picture to draw, or to change when `source` is given."""

    prompt: str
    shape: ImageShape = ImageShape.SQUARE
    quality: ImageQuality = ImageQuality.MEDIUM
    source: bytes | None = None
    """The picture to change, as a PNG, JPEG or WebP file."""
    source_type: str | None = None

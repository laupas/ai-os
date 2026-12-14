from enum import StrEnum


class ImageQuality(StrEnum):
    """How much work the model puts into a picture: the higher, the slower and the
    dearer (about 1, 4 and 17 US cents a square picture with gpt-image-1)."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

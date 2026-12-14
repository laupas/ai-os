from enum import StrEnum


class ImageQuality(StrEnum):
    """How much work the model puts into a picture: the higher, the slower and the
    dearer. OpenAI takes it as is; Gemini draws `high` at 2K, the others at 1K."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

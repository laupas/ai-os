from enum import StrEnum


class ImageShape(StrEnum):
    """The picture's format, as an agent asks for it."""

    SQUARE = "square"
    PORTRAIT = "portrait"
    LANDSCAPE = "landscape"

    @property
    def size(self) -> str:
        """The size OpenAI's image models take for it."""
        return {
            ImageShape.SQUARE: "1024x1024",
            ImageShape.PORTRAIT: "1024x1536",
            ImageShape.LANDSCAPE: "1536x1024",
        }[self]

    @property
    def aspect_ratio(self) -> str:
        """The aspect ratio Gemini's image models take for it."""
        return {
            ImageShape.SQUARE: "1:1",
            ImageShape.PORTRAIT: "2:3",
            ImageShape.LANDSCAPE: "3:2",
        }[self]

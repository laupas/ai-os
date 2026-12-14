from enum import StrEnum


class ArtifactFormat(StrEnum):
    """What an artifact is written in. A text format's content is the text itself;
    a picture's (`PNG`) is its bytes in base64, like `StoredImage.data`."""

    HTML = "html"
    MARKDOWN = "markdown"
    PNG = "png"

    @classmethod
    def text_formats(cls) -> list["ArtifactFormat"]:
        return [f for f in cls if f.is_text]

    @property
    def is_text(self) -> bool:
        return self is not ArtifactFormat.PNG

    @property
    def extension(self) -> str:
        return {
            ArtifactFormat.HTML: "html",
            ArtifactFormat.MARKDOWN: "md",
            ArtifactFormat.PNG: "png",
        }[self]

    @property
    def mime_type(self) -> str:
        return {
            ArtifactFormat.HTML: "text/html",
            ArtifactFormat.MARKDOWN: "text/markdown",
            ArtifactFormat.PNG: "image/png",
        }[self]

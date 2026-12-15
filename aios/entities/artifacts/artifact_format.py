from enum import StrEnum


class ArtifactFormat(StrEnum):
    """What an artifact is written in. A text format's content is the text itself;
    a binary one's (`PNG`, `PDF`) is its bytes in base64, like `StoredImage.data`."""

    HTML = "html"
    MARKDOWN = "markdown"
    PNG = "png"
    PDF = "pdf"
    """Only a file a person sent (a mail's attachment); agents do not write PDFs."""

    @classmethod
    def text_formats(cls) -> list["ArtifactFormat"]:
        return [f for f in cls if f.is_text]

    @property
    def is_text(self) -> bool:
        return self not in (ArtifactFormat.PNG, ArtifactFormat.PDF)

    @property
    def is_picture(self) -> bool:
        return self is ArtifactFormat.PNG

    @property
    def extension(self) -> str:
        return {
            ArtifactFormat.HTML: "html",
            ArtifactFormat.MARKDOWN: "md",
            ArtifactFormat.PNG: "png",
            ArtifactFormat.PDF: "pdf",
        }[self]

    @property
    def mime_type(self) -> str:
        return {
            ArtifactFormat.HTML: "text/html",
            ArtifactFormat.MARKDOWN: "text/markdown",
            ArtifactFormat.PNG: "image/png",
            ArtifactFormat.PDF: "application/pdf",
        }[self]

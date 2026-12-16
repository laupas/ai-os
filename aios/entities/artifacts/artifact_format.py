from enum import StrEnum


class ArtifactFormat(StrEnum):
    """What an artifact is written in. A text format's content is the text itself;
    a binary one's (`PNG`, `PDF`, `XLSX`) is its bytes in base64, like
    `StoredImage.data`.

    The document formats (`is_document`) are files a person sent, read by the agent
    through `DocumentReaders`; agents write only `XLSX` of them."""

    HTML = "html"
    MARKDOWN = "markdown"
    PNG = "png"
    PDF = "pdf"
    """Only a file a person sent (a mail's attachment); agents do not write PDFs."""
    XLSX = "xlsx"
    """An Excel workbook: one a person sent, or one an agent wrote with
    `create_spreadsheet`. Only ever handed out as a download."""
    DOCX = "docx"
    """A Word document a person sent."""
    PPTX = "pptx"
    """A PowerPoint presentation a person sent."""
    CSV = "csv"
    """A CSV file a person sent, kept as the bytes it came in (any encoding)."""
    TXT = "txt"
    """Any other text file a person sent (code, YAML, JSON, notes), kept as the
    bytes it came in, under its own name (`Artifact.file_name`)."""

    @classmethod
    def text_formats(cls) -> list["ArtifactFormat"]:
        return [f for f in cls if f.is_text]

    @property
    def is_text(self) -> bool:
        return self in (ArtifactFormat.HTML, ArtifactFormat.MARKDOWN)

    @property
    def is_picture(self) -> bool:
        return self is ArtifactFormat.PNG

    @property
    def is_document(self) -> bool:
        """A document a person may send for the agent to read."""
        return not self.is_text and not self.is_picture

    @property
    def download_only(self) -> bool:
        """A file the console never shows itself, only hands out to be saved."""
        return self.is_document

    @property
    def extension(self) -> str:
        return {
            ArtifactFormat.HTML: "html",
            ArtifactFormat.MARKDOWN: "md",
            ArtifactFormat.PNG: "png",
            ArtifactFormat.PDF: "pdf",
            ArtifactFormat.XLSX: "xlsx",
            ArtifactFormat.DOCX: "docx",
            ArtifactFormat.PPTX: "pptx",
            ArtifactFormat.CSV: "csv",
            ArtifactFormat.TXT: "txt",
        }[self]

    @property
    def mime_type(self) -> str:
        return {
            ArtifactFormat.HTML: "text/html",
            ArtifactFormat.MARKDOWN: "text/markdown",
            ArtifactFormat.PNG: "image/png",
            ArtifactFormat.PDF: "application/pdf",
            ArtifactFormat.XLSX: (
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            ),
            ArtifactFormat.DOCX: (
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            ),
            ArtifactFormat.PPTX: (
                "application/vnd.openxmlformats-officedocument.presentationml.presentation"
            ),
            ArtifactFormat.CSV: "text/csv",
            ArtifactFormat.TXT: "text/plain",
        }[self]

from collections.abc import Sequence

from aios.conversations.document_error import DocumentError
from aios.conversations.document_reader import DocumentReader
from aios.conversations.plain_text_reader import PlainTextReader
from aios.conversations.slides_reader import SlidesReader
from aios.conversations.spreadsheet_reader import SpreadsheetReader
from aios.conversations.word_reader import WordReader
from aios.entities.artifacts.artifact import Artifact
from aios.entities.artifacts.artifact_format import ArtifactFormat

PDF_MAGIC = b"%PDF-"
MAX_BYTES = 32 * 1024 * 1024
"""Claude reads a PDF up to this size; a larger document is not kept."""


class DocumentReaders:
    """Every kind of document a person may send: tells what a file really is, by
    its bytes (a text file by what it holds, whatever it is called), and turns it into
    what the agent reads. A PDF the agent reads itself; the rest as text."""

    def __init__(self, readers: Sequence[DocumentReader]) -> None:
        self._readers = list(readers)

    @classmethod
    def standard(cls) -> "DocumentReaders":
        return cls(
            [
                SpreadsheetReader(),
                WordReader(),
                SlidesReader(),
                PlainTextReader(ArtifactFormat.CSV, "CSV file", suffixes=(".csv",)),
                PlainTextReader(ArtifactFormat.TXT, "Text file"),
            ]
        )

    def format_of(self, data: bytes, name: str) -> ArtifactFormat | None:
        """What the file is, or None for one that is no document read here, or is
        larger than `MAX_BYTES`."""
        if len(data) > MAX_BYTES:
            return None
        if data.startswith(PDF_MAGIC):
            return ArtifactFormat.PDF
        for reader in self._readers:
            if reader.readable(data, name):
                return reader.format
        return None

    def text(self, document: Artifact) -> str:
        """A document (not a PDF) as the text the agent reads; one that cannot be
        read says so instead."""
        reader = next((r for r in self._readers if r.format is document.format), None)
        if reader is None:
            return f'"{document.title}" is a {document.format.value} file, which is not read here.'
        try:
            return reader.text(document.data, document.title)
        except DocumentError as exc:
            return f'"{document.title}" ({document.format.value}) could not be read: {exc}.'

import csv
import io

from aios.conversations.document_error import DocumentError
from aios.conversations.document_preview_view import DocumentPreviewView
from aios.conversations.document_readers import DocumentReaders
from aios.conversations.plain_text_reader import PlainTextReader
from aios.conversations.preview_sheet import PreviewSheet
from aios.conversations.spreadsheet_reader import SpreadsheetReader
from aios.entities.artifacts.artifact import Artifact
from aios.entities.artifacts.artifact_format import ArtifactFormat

MAX_ROWS = 200
MAX_COLUMNS = 40
MAX_TEXT = 100_000
"""A preview is a look, not the file: the download is the whole of it."""


class DocumentPreview:
    """A document's preview for the console (`DocumentPreviewView`): built from the
    same readers the agent's text comes from, so nothing in it runs and the
    preview shows what the agent saw."""

    def __init__(
        self,
        readers: DocumentReaders | None = None,
        spreadsheets: SpreadsheetReader | None = None,
    ) -> None:
        self._readers = readers or DocumentReaders.standard()
        self._spreadsheets = spreadsheets or SpreadsheetReader()

    def of(self, document: Artifact) -> DocumentPreviewView:
        format = document.format
        try:
            if format is ArtifactFormat.XLSX:
                sheets = self._spreadsheets.sheets(document.data, MAX_ROWS, MAX_COLUMNS)
                return DocumentPreviewView(kind="sheets", sheets=sheets)
            if format is ArtifactFormat.CSV:
                return DocumentPreviewView(kind="sheets", sheets=[self._csv(document)])
            if format in (ArtifactFormat.DOCX, ArtifactFormat.PPTX):
                text = self._readers.text(document).split("\n", 1)[-1].lstrip("\n")
                return DocumentPreviewView(kind="markdown", text=text[:MAX_TEXT])
            if format is ArtifactFormat.TXT:
                text = PlainTextReader.decoded(document.data)
                return DocumentPreviewView(kind="text", text=text[:MAX_TEXT])
        except DocumentError as exc:
            return DocumentPreviewView(kind="text", text=f"This file cannot be previewed: {exc}.")
        return DocumentPreviewView(kind="none")

    @staticmethod
    def _csv(document: Artifact) -> PreviewSheet:
        text = PlainTextReader.decoded(document.data)
        try:
            dialect: type[csv.Dialect] | csv.Dialect = csv.Sniffer().sniff(
                text[:8192], delimiters=",;\t|"
            )
        except csv.Error:
            dialect = csv.excel
        rows: list[list[str]] = []
        more_rows = more_columns = False
        for row in csv.reader(io.StringIO(text), dialect):
            if len(rows) == MAX_ROWS:
                more_rows = True
                break
            more_columns = more_columns or len(row) > MAX_COLUMNS
            rows.append(row[:MAX_COLUMNS])
        return PreviewSheet(
            name=document.file_name, rows=rows, more_rows=more_rows, more_columns=more_columns
        )

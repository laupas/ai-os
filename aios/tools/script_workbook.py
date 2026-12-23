import io
import re
import zipfile

from openpyxl import load_workbook

from aios.conversations.document_error import DocumentError
from aios.conversations.office_archive import OfficeArchive
from aios.conversations.spreadsheet_error import SpreadsheetError
from aios.tools.formula_guard import FormulaGuard
from aios.tools.spreadsheet_writer import SpreadsheetWriter

CONTENT_TYPES = "[Content_Types].xml"
FORBIDDEN = re.compile(
    r"(^|/)(externalLinks|embeddings|activeX|ctrlProps|customUI)/|vbaProject|connections\.xml"
    r"|queryTables?/|oleObject",
    re.IGNORECASE,
)
"""Parts that run code or reach past the workbook: macros, links to other files,
data connections, embedded objects."""
EXTERNAL = re.compile(rb'TargetMode\s*=\s*["\']External["\']', re.IGNORECASE)


class ScriptWorkbook:
    """Takes an Excel workbook a `run_python` script wrote as safely as one
    `create_spreadsheet` writes: opened through `OfficeArchive` (no zip bomb),
    refused when it holds macros, links to other files or data connections, every
    formula and defined name held to `FormulaGuard`, then written again by
    openpyxl, compressed and marked as AI-generated (`SpreadsheetWriter.mark`)."""

    def __init__(self, formulas: FormulaGuard | None = None) -> None:
        self._formulas = formulas or FormulaGuard()

    def clean(self, data: bytes, title: str) -> bytes:
        """The workbook as ai-os hands it out; raises `SpreadsheetError`."""
        try:
            archive = OfficeArchive.open(data, CONTENT_TYPES)
        except DocumentError as exc:
            raise SpreadsheetError(str(exc)) from exc
        with archive:
            self._check_parts(archive)
        try:
            book = load_workbook(io.BytesIO(data), keep_vba=False, keep_links=False)
        except Exception as exc:
            raise SpreadsheetError(f"it cannot be read: {type(exc).__name__}") from exc
        for sheet in book.worksheets:
            for row in sheet.iter_rows():
                for cell in row:
                    if cell.data_type == "f":
                        self._check(str(getattr(cell.value, "text", cell.value)), cell.coordinate)
        for name, defined in book.defined_names.items():
            if defined.value:
                self._check(str(defined.value), name)
        SpreadsheetWriter.mark(book, title)
        out = io.BytesIO()
        book.save(out)
        return out.getvalue()

    @staticmethod
    def _check_parts(archive: zipfile.ZipFile) -> None:
        for part in archive.namelist():
            if FORBIDDEN.search(part):
                raise SpreadsheetError(f"it holds {part}, which reaches past the workbook")
            if part.endswith(".rels") and EXTERNAL.search(archive.read(part)):
                raise SpreadsheetError(f"{part} links to something outside the workbook")

    def _check(self, formula: str, where: str) -> None:
        try:
            self._formulas.check(formula)
        except SpreadsheetError as exc:
            raise SpreadsheetError(f"{where}: {exc}") from exc

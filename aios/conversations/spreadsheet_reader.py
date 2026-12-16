import io
from datetime import date, datetime, time
from typing import Any

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from aios.conversations.document_error import DocumentError
from aios.conversations.document_reader import MAX_CHARS
from aios.conversations.office_archive import OfficeArchive
from aios.conversations.preview_sheet import PreviewSheet
from aios.conversations.spreadsheet_error import SpreadsheetError
from aios.entities.artifacts.artifact_format import ArtifactFormat


class SpreadsheetReader:
    """Turns an Excel workbook (.xlsx) into text the agent can read, since Claude
    reads PDFs and pictures but no spreadsheets.

    Each sheet is a block of tab-separated rows, each row led by its number and the
    columns named by letter, so the agent can point at a cell (`C12`). Formulas are
    read as the values Excel saved with them; a workbook never opened in Excel after
    writing has none, and those cells read empty. Long workbooks are cut at
    `MAX_CHARS`, saying so."""

    format = ArtifactFormat.XLSX

    def readable(self, data: bytes, name: str = "") -> bool:
        try:
            self._open(data)
        except SpreadsheetError:
            return False
        return True

    def text(self, data: bytes, title: str = "workbook") -> str:
        """Raises `SpreadsheetError` for anything that is not an xlsx workbook."""
        book = self._open(data)
        try:
            parts = [f'Excel workbook "{title}", {len(book.worksheets)} sheet(s).']
            used = len(parts[0])
            for sheet in book.worksheets:
                block, cut = self._sheet(sheet, MAX_CHARS - used)
                parts.append(block)
                used += len(block)
                if cut:
                    parts.append("[The rest of the workbook is left out: it is too long.]")
                    break
            return "\n\n".join(parts)
        finally:
            book.close()

    def sheets(self, data: bytes, max_rows: int, max_columns: int) -> list[PreviewSheet]:
        """The first rows and columns of each sheet, cells as text as `text` reads
        them (empty rows kept, so a row's place is its number)."""
        book = self._open(data)
        try:
            out: list[PreviewSheet] = []
            for sheet in book.worksheets:
                rows: list[list[str]] = []
                more_rows = more_columns = False
                for values in sheet.iter_rows(values_only=True):
                    if len(rows) == max_rows:
                        more_rows = True
                        break
                    cells = [self._cell(v) for v in values]
                    while cells and not cells[-1]:
                        cells.pop()
                    more_columns = more_columns or len(cells) > max_columns
                    rows.append(cells[:max_columns])
                while rows and not rows[-1]:
                    rows.pop()
                out.append(
                    PreviewSheet(
                        name=sheet.title,
                        rows=rows,
                        more_rows=more_rows,
                        more_columns=more_columns,
                    )
                )
            return out
        finally:
            book.close()

    def _open(self, data: bytes) -> Any:
        try:
            OfficeArchive.open(data, "xl/workbook.xml").close()
        except DocumentError as exc:
            raise SpreadsheetError(f"not an xlsx workbook: {exc}") from exc
        try:
            return load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        except Exception as exc:
            raise SpreadsheetError(f"the workbook cannot be opened: {type(exc).__name__}") from exc

    def _sheet(self, sheet: Any, room: int) -> tuple[str, bool]:
        """The sheet as text, and whether it had to be cut to fit `room`."""
        rows: list[str] = []
        width = 0
        used = 0
        cut = False
        for number, values in enumerate(sheet.iter_rows(values_only=True), start=1):
            cells = [self._cell(v) for v in values]
            while cells and not cells[-1]:
                cells.pop()
            if not cells:
                continue
            line = f"{number}\t" + "\t".join(cells)
            if used + len(line) + 1 > room - 200:
                cut = True
                break
            rows.append(line)
            used += len(line) + 1
            width = max(width, len(cells))
        head = f'Sheet "{sheet.title}"'
        if not rows:
            return f"{head}: empty.", cut
        letters = "\t".join(get_column_letter(i) for i in range(1, width + 1))
        tail = ["[Rows after this are left out: the sheet is too long.]"] if cut else []
        return "\n".join([f"{head}:", f"row\t{letters}", *rows, *tail]), cut

    @staticmethod
    def _cell(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, bool):
            return "TRUE" if value else "FALSE"
        if isinstance(value, datetime):
            return value.isoformat(sep=" ", timespec="minutes").removesuffix(" 00:00")
        if isinstance(value, date | time):
            return value.isoformat()
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value).replace("\t", " ").replace("\r", " ").replace("\n", " ")

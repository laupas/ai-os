import io
import re
from datetime import datetime
from typing import Any

from openpyxl import Workbook
from openpyxl.packaging.custom import BoolProperty, StringProperty
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from aios.conversations.spreadsheet_error import SpreadsheetError
from aios.tools.ai_content_mark import GENERATOR
from aios.tools.formula_guard import FormulaGuard
from aios.tools.sheet_spec import SheetSpec

MAX_SHEETS = 20
MAX_CELLS = 200_000
MAX_TEXT = 32_767
"""What one Excel cell holds at most."""
UNSAFE_NAME = re.compile(r"[\[\]:*?/\\]")
MAX_WIDTH = 60


class SpreadsheetWriter:
    """Writes the Excel workbook (.xlsx) `create_spreadsheet` makes from sheets of
    rows. Text that starts with `=` stays text; only a cell given as
    `{"formula": …}` is a formula, and that passes `FormulaGuard`.

    The workbook is marked as AI-generated (EU AI Act, Art. 50(2)) in its document
    properties: the author, a description, and a custom property `ai-generated`."""

    def __init__(self, formulas: FormulaGuard | None = None) -> None:
        self._formulas = formulas or FormulaGuard()

    def write(self, title: str, sheets: list[SheetSpec]) -> bytes:
        """Raises `SpreadsheetError` for sheets that cannot be written."""
        if not sheets:
            raise SpreadsheetError("a workbook needs at least one sheet")
        if len(sheets) > MAX_SHEETS:
            raise SpreadsheetError(f"a workbook may have at most {MAX_SHEETS} sheets")
        if sum(len(r) for s in sheets for r in s.rows) > MAX_CELLS:
            raise SpreadsheetError(f"a workbook may have at most {MAX_CELLS} cells")
        book = Workbook()
        book.remove(book.active)
        names: set[str] = set()
        for spec in sheets:
            self._sheet(book, self._name(spec.name, names), spec)
        self.mark(book, title)
        out = io.BytesIO()
        book.save(out)
        return out.getvalue()

    def _sheet(self, book: Workbook, name: str, spec: SheetSpec) -> None:
        sheet = book.create_sheet(name)
        widths: dict[int, int] = {}
        for r, row in enumerate(spec.rows, start=1):
            for c, value in enumerate(row, start=1):
                cell = sheet.cell(row=r, column=c)
                shown = self._fill(cell, value, f"{name}!{get_column_letter(c)}{r}")
                widths[c] = max(widths.get(c, 0), len(shown))
                if spec.header and r == 1:
                    cell.font = Font(bold=True)
        for c, width in widths.items():
            sheet.column_dimensions[get_column_letter(c)].width = min(MAX_WIDTH, width + 2)
        if spec.header and len(spec.rows) > 1 and widths:
            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = f"A1:{get_column_letter(max(widths))}{len(spec.rows)}"

    def _fill(self, cell: Any, value: Any, where: str) -> str:
        """Puts `value` into `cell`; what it shows, roughly, for the column width."""
        if value is None:
            return ""
        if isinstance(value, bool | int | float):
            cell.value = value
            return str(value)
        if isinstance(value, dict):
            return self._special(cell, value, where)
        if isinstance(value, str):
            if len(value) > MAX_TEXT:
                raise SpreadsheetError(f"{where}: text longer than {MAX_TEXT} characters")
            cell.value = value
            cell.data_type = "s"  # text, even one starting with "=": never a formula
            return max(value.split("\n"), key=len)
        raise SpreadsheetError(f"{where}: a cell is text, a number, true/false, null or an object")

    def _special(self, cell: Any, value: dict[str, Any], where: str) -> str:
        if set(value) == {"formula"} and isinstance(value["formula"], str):
            try:
                cell.value = self._formulas.check(value["formula"])
            except SpreadsheetError as exc:
                raise SpreadsheetError(f"{where}: {exc}") from exc
            return "0000000000"
        if set(value) == {"date"} and isinstance(value["date"], str):
            try:
                parsed = datetime.fromisoformat(value["date"])
            except ValueError as exc:
                raise SpreadsheetError(f"{where}: {value['date']!r} is no ISO date") from exc
            if parsed.time() == datetime.min.time() and len(value["date"]) <= 10:
                cell.value = parsed.date()
                cell.number_format = "yyyy-mm-dd"
                return "0000-00-00"
            cell.value = parsed.replace(tzinfo=None)
            cell.number_format = "yyyy-mm-dd hh:mm"
            return "0000-00-00 00:00"
        raise SpreadsheetError(f'{where}: an object cell is {{"formula": …}} or {{"date": …}}')

    @staticmethod
    def _name(wanted: str, taken: set[str]) -> str:
        """A sheet name Excel takes: no `[]:*?/\\`, 31 characters, unique."""
        base = UNSAFE_NAME.sub(" ", wanted).strip().strip("'")[:31] or "Sheet"
        name, n = base, 1
        while name.lower() in taken:
            n += 1
            suffix = f" ({n})"
            name = base[: 31 - len(suffix)] + suffix
        taken.add(name.lower())
        return name

    @staticmethod
    def mark(book: Workbook, title: str) -> None:
        """Marks `book` as AI-generated by ai-os, titled `title`."""
        book.properties.title = title
        book.properties.creator = GENERATOR
        book.properties.lastModifiedBy = GENERATOR
        book.properties.description = "AI-generated by ai-os."
        book.properties.keywords = "ai-generated"
        book.custom_doc_props.append(BoolProperty(name="ai-generated", value=True))
        book.custom_doc_props.append(StringProperty(name="generator", value=GENERATOR))

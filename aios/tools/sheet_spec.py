from typing import Any

from pydantic import BaseModel, Field


class SheetSpec(BaseModel):
    """One sheet of a workbook `create_spreadsheet` writes: its rows, each a list of
    cells. A cell is text, a number, true/false, null (empty), or an object:
    `{"formula": "SUM(B2:B9)"}` or `{"date": "2026-12-16"}`."""

    name: str = "Sheet1"
    rows: list[list[Any]] = Field(default=[])
    header: bool = True
    """The first row names the columns: bold, frozen, with a filter."""

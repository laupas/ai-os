from pydantic import BaseModel


class PreviewSheet(BaseModel):
    """One sheet of a workbook (or a CSV file) as the console previews it: the
    first rows, each a list of cells as text, and whether there is more."""

    name: str
    rows: list[list[str]]
    more_rows: bool = False
    more_columns: bool = False

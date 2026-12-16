import re

from aios.conversations.spreadsheet_error import SpreadsheetError

MAX_FORMULA = 2_000
FUNCTION = re.compile(r"([A-Za-z_][A-Za-z0-9._]*)\s*\(")
OUTSIDE = {
    "CALL",
    "DDE",
    "EXEC",
    "FILTERXML",
    "HYPERLINK",
    "IMAGE",
    "IMPORTDATA",
    "IMPORTFEED",
    "IMPORTHTML",
    "IMPORTRANGE",
    "IMPORTXML",
    "REGISTER",
    "REGISTER.ID",
    "RTD",
    "STOCKHISTORY",
    "WEBSERVICE",
}
"""Functions that reach past the workbook: fetch a URL, call a program, link out."""


class FormulaGuard:
    """Checks a formula an agent writes into a workbook. The agent may have read
    the data from anywhere, so a formula must stay inside the workbook: no function
    that fetches or calls something (`OUTSIDE`), no other workbook (`[book]`), no
    DDE (`app|topic`). Arithmetic, lookups and references between the workbook's
    own sheets are fine."""

    def check(self, formula: str) -> str:
        """The formula with its leading `=`; raises `SpreadsheetError`."""
        body = formula.strip().removeprefix("=").strip()
        if not body:
            raise SpreadsheetError("a formula is empty")
        if len(body) > MAX_FORMULA:
            raise SpreadsheetError(f"a formula is longer than {MAX_FORMULA} characters")
        if "[" in body or "|" in body:
            raise SpreadsheetError(f"={body}: a formula may not reach another file or program")
        for name in FUNCTION.findall(body):
            if name.upper().removeprefix("_XLFN.").removeprefix("_XLWS.") in OUTSIDE:
                raise SpreadsheetError(f"={body}: {name} reaches outside the workbook")
        return f"={body}"

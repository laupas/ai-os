from typing import Literal

from pydantic import BaseModel

from aios.conversations.preview_sheet import PreviewSheet


class DocumentPreviewView(BaseModel):
    """What the console shows of a document when its card is opened: a workbook
    or a CSV file as `sheets`, a Word, PowerPoint or text file as `text`
    (`markdown` when it is the outline a reader made, so headings and tables
    show), or `none` for what is not previewed (a PDF)."""

    kind: Literal["sheets", "text", "markdown", "none"]
    sheets: list[PreviewSheet] = []
    text: str = ""

from pydantic import BaseModel

from aios.entities.approvals.preview_format import PreviewFormat


class PreviewSection(BaseModel):
    """The content that is approved (a post, a message, a document), in full."""

    format: PreviewFormat = PreviewFormat.TEXT
    body: str
    label: str = ""

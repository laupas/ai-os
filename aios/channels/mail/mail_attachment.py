from pydantic import BaseModel


class MailAttachment(BaseModel):
    """A file in a mail, as named and typed by its sender (neither is believed)."""

    name: str
    mime_type: str
    data: bytes

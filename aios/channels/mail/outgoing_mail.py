from pydantic import BaseModel


class OutgoingMail(BaseModel):
    """A mail ai-os sends."""

    to: str
    sender: str
    """The From address."""
    subject: str
    text: str
    reply_to: str | None = None
    headers: dict[str, str] = {}
    attachments: list[tuple[str, bytes]] = []
    """File name and bytes."""
    auto_submitted: str = "auto-generated"
    """`Auto-Submitted` (RFC 3834): `auto-replied` for an answer to a mail, so
    other robots do not answer it again; `auto-generated` for a message ai-os
    starts."""

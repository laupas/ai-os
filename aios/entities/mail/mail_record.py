from datetime import datetime

from pydantic import BaseModel

from aios.entities.mail.mail_direction import MailDirection


class MailRecord(BaseModel):
    """One mail ai-os received or sent, by its Message-ID, so a reply (its
    In-Reply-To and References) finds its conversation again.

    `id` is a hash of the Message-ID (an id the store can take); `thread` is the
    Message-ID that started the conversation, and with `address` (the user's) the
    conversation's mail binding."""

    id: str
    message_id: str
    thread: str
    address: str
    subject: str = ""
    reply_to: str | None = None
    """For a received mail: the ai-os address it was sent to (a route's alias), so
    replies in its conversation ask to be answered there."""
    direction: MailDirection
    created_at: datetime

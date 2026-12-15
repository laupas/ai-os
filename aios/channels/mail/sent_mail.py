from pydantic import BaseModel


class SentMail(BaseModel):
    """What came of sending a mail: whether Resend took it, and the Message-ID it
    gave it (None when that could not be learnt), which a reply will refer to."""

    ok: bool
    detail: str = ""
    message_id: str | None = None

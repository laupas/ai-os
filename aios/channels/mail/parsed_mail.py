from datetime import datetime

from pydantic import BaseModel

from aios.channels.mail.mail_attachment import MailAttachment


class ParsedMail(BaseModel):
    """A received mail read into its parts. Everything here except what the
    transport added (`recipients`) was written by the sender."""

    message_id: str
    in_reply_to: list[str] = []
    references: list[str] = []
    senders: list[str] = []
    """The From addresses, lower-cased; a mail ai-os takes has exactly one."""
    sender_name: str = ""
    recipients: list[str] = []
    """Where it was delivered, lower-cased."""
    subject: str = ""
    date: datetime | None = None
    text: str = ""
    """The plain text, or the visible text of the HTML when there is none."""
    attachments: list[MailAttachment] = []
    automatic: bool = False
    """An auto-reply, a list or bulk mail, a bounce: never answered."""

    @property
    def sender(self) -> str:
        return self.senders[0] if len(self.senders) == 1 else ""

    def refers_to(self) -> list[str]:
        """The Message-IDs it answers, nearest first."""
        return [*self.in_reply_to, *reversed(self.references)]

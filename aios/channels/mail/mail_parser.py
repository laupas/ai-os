import logging
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import getaddresses, parsedate_to_datetime

from aios.channels.mail.html_to_text import HtmlToText
from aios.channels.mail.mail_attachment import MailAttachment
from aios.channels.mail.parsed_mail import ParsedMail
from aios.channels.mail.received_mail import ReceivedMail

log = logging.getLogger(__name__)

BULK = {"bulk", "list", "junk", "auto_reply"}
DAEMONS = ("mailer-daemon@", "postmaster@", "noreply@", "no-reply@")


class MailParser:
    """Reads a received message (RFC 5322 bytes) into a `ParsedMail`, with the
    standard library only. A part it cannot decode is left out, never guessed."""

    def parse(self, mail: ReceivedMail) -> ParsedMail:
        message = BytesParser(policy=policy.default).parsebytes(mail.raw)
        assert isinstance(message, EmailMessage)
        senders = getaddresses(message.get_all("From", []))
        recipients = mail.recipients or [
            a for _, a in getaddresses(message.get_all("To", []) + message.get_all("Cc", []))
        ]
        return ParsedMail(
            message_id=self._id(message.get("Message-ID", "")),
            in_reply_to=self._ids(message.get("In-Reply-To", "")),
            references=self._ids(message.get("References", "")),
            senders=[a.lower() for _, a in senders if a],
            sender_name=senders[0][0] if senders else "",
            recipients=[r.strip().lower() for r in recipients if r.strip()],
            subject=str(message.get("Subject", "")).strip(),
            date=self._date(message.get("Date")),
            text=self._text(message),
            attachments=self._attachments(message),
            automatic=self._automatic(message, [a.lower() for _, a in senders]),
        )

    @staticmethod
    def _id(value: object) -> str:
        found = MailParser._ids(str(value))
        return found[0] if found else ""

    @staticmethod
    def _ids(value: object) -> list[str]:
        text = str(value or "")
        found: list[str] = []
        start = text.find("<")
        while start != -1:
            end = text.find(">", start)
            if end == -1:
                break
            if end - start > 2:
                found.append(text[start : end + 1].strip())
            start = text.find("<", end)
        return found

    @staticmethod
    def _date(value: object) -> object:
        try:
            return parsedate_to_datetime(str(value)) if value else None
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _text(message: EmailMessage) -> str:
        for preference in (("plain",), ("html",)):
            body = message.get_body(preferencelist=preference)
            if body is None:
                continue
            try:
                content = body.get_content()
            except (LookupError, ValueError) as exc:
                log.warning("mail body not readable: %s", exc)
                continue
            if not isinstance(content, str):
                continue
            return content.strip() if preference == ("plain",) else HtmlToText.convert(content)
        return ""

    @staticmethod
    def _attachments(message: EmailMessage) -> list[MailAttachment]:
        found: list[MailAttachment] = []
        for part in message.iter_attachments():
            assert isinstance(part, EmailMessage)
            try:
                data = part.get_payload(decode=True)
            except (LookupError, ValueError):
                continue
            if not isinstance(data, bytes) or not data:
                continue
            name = part.get_filename() or "attachment"
            found.append(MailAttachment(name=name, mime_type=part.get_content_type(), data=data))
        return found

    @staticmethod
    def _automatic(message: EmailMessage, senders: list[str]) -> bool:
        auto = str(message.get("Auto-Submitted", "no")).strip().lower()
        precedence = str(message.get("Precedence", "")).strip().lower()
        return (
            auto != "no"
            or precedence in BULK
            or message.get("List-Id") is not None
            or message.get("X-Autoreply") is not None
            or any(s.startswith(DAEMONS) for s in senders)
        )

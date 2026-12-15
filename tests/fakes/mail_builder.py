from email.message import EmailMessage

from aios.channels.mail.mail_auth_result import MailAuthResult
from aios.channels.mail.mail_authentication import MailAuthentication
from aios.channels.mail.received_mail import ReceivedMail

PASSED = MailAuthentication(
    spf=MailAuthResult.PASS, dkim=MailAuthResult.PASS, dmarc=MailAuthResult.PASS
)


def mail(
    text: str = "Hello",
    sender: str = "Alice <alice@example.com>",
    to: str = "ai-os@in.example.com",
    subject: str = "Question",
    message_id: str = "<m1@example.com>",
    in_reply_to: str | None = None,
    references: str | None = None,
    html: str | None = None,
    attachments: list[tuple[str, str, bytes]] | None = None,
    headers: dict[str, str] | None = None,
    authentication: MailAuthentication = PASSED,
    recipients: list[str] | None = None,
) -> ReceivedMail:
    """A received mail as Resend would hand it over."""
    message = EmailMessage()
    message["From"] = sender
    message["To"] = to
    message["Subject"] = subject
    message["Message-ID"] = message_id
    message["Date"] = "Mon, 14 Dec 2026 10:00:00 +0100"
    if in_reply_to:
        message["In-Reply-To"] = in_reply_to
    if references:
        message["References"] = references
    for name, value in (headers or {}).items():
        message[name] = value
    if text is not None:
        message.set_content(text)
    if html is not None:
        if text is None:
            message.set_content(html, subtype="html")
        else:
            message.add_alternative(html, subtype="html")
    for name, kind, data in attachments or []:
        main, sub = kind.split("/", 1)
        message.add_attachment(data, maintype=main, subtype=sub, filename=name)
    return ReceivedMail(
        raw=message.as_bytes(),
        authentication=authentication,
        recipients=recipients if recipients is not None else [to.split("<")[-1].strip(">")],
        transport_id="e1",
    )

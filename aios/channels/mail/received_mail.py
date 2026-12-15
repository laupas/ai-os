from pydantic import BaseModel

from aios.channels.mail.mail_authentication import MailAuthentication


class ReceivedMail(BaseModel):
    """A mail as a transport delivered it: the whole message, unparsed, and what
    the receiving server found about its sender."""

    raw: bytes
    authentication: MailAuthentication
    recipients: list[str] = []
    """The addresses it was delivered to, as the transport saw them (better than
    the To header, which the sender wrote and which leaves out Bcc)."""
    transport_id: str = ""

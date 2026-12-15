from aios.channels.mail.outgoing_mail import OutgoingMail
from aios.channels.mail.received_mail import ReceivedMail
from aios.channels.mail.resend_mail_api import ResendMailApi
from aios.channels.mail.sent_mail import SentMail


class FakeResendApi(ResendMailApi):
    """Resend in memory: mails waiting to be fetched by id, and what was sent, each
    given a Message-ID like Resend's."""

    def __init__(self) -> None:
        super().__init__("re_test")
        self.inbox: dict[str, ReceivedMail] = {}
        self.sent: list[OutgoingMail] = []
        self.sent_ids: list[str] = []

    async def send(self, mail: OutgoingMail, learn_id: bool = True) -> SentMail:
        self.sent.append(mail)
        message_id = f"<sent-{len(self.sent)}@resend.example>"
        self.sent_ids.append(message_id)
        return SentMail(ok=True, message_id=message_id if learn_id else None)

    async def received(self, email_id: str) -> ReceivedMail:
        return self.inbox[email_id]

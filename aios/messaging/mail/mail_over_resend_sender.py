from aios.channels.mail.outgoing_mail import OutgoingMail
from aios.channels.mail.resend_mail_api import ResendMailApi
from aios.entities.users.channel_account import ChannelAccount
from aios.messaging.delivery_result import DeliveryResult
from aios.messaging.message_sender import MessageSender


class MailOverResendSender(MessageSender):
    """Sends mail through the Resend API (`ResendMailApi`, the one client ai-os has
    for it), as helpino.ai and pergalino.ch do.

    Unlike those, a failed send is reported back, never swallowed.
    """

    def __init__(self, api_key: str | None, mail_from: str | None) -> None:
        self._api = ResendMailApi(api_key)
        self._api_key = api_key
        self._mail_from = mail_from

    @property
    def name(self) -> str:
        return "mail"

    async def send(
        self, account: ChannelAccount, text: str, subject: str | None = None
    ) -> DeliveryResult:
        if not self._api_key or not self._mail_from:
            return DeliveryResult(ok=False, detail="RESEND_API_KEY or AIOS_MAIL_FROM is not set")
        sent = await self._api.send(
            OutgoingMail(
                to=account.address,
                sender=self._mail_from,
                subject=subject or "Message from ai-os",
                text=text,
            ),
            learn_id=False,
        )
        return DeliveryResult(ok=sent.ok, detail=sent.detail)

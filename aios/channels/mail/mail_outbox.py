import logging
from collections.abc import Callable

from aios.channels.mail.mail_settings import MailSettings
from aios.channels.mail.mail_threading import MailThreading
from aios.channels.mail.outgoing_mail import OutgoingMail
from aios.channels.mail.resend_mail_api import ResendMailApi
from aios.channels.mail.sent_mail import SentMail
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.mail.mail_direction import MailDirection

log = logging.getLogger(__name__)


class MailOutbox:
    """What ai-os sends in a mail conversation: replies in the recipient's thread
    (Re: subject, In-Reply-To, References), each recorded by the Message-ID Resend
    gave it, so the answer to it finds the conversation again. Replies go out from
    `AIOS_MAIL_FROM` with `Reply-To` the address the conversation's first mail was
    sent to, so the answer comes back the same way."""

    def __init__(
        self,
        settings: Callable[[], MailSettings],
        threading: MailThreading,
        api: Callable[[MailSettings], ResendMailApi] = lambda s: ResendMailApi(s.api_key),
    ) -> None:
        self._settings = settings
        self._threading = threading
        self._api = api

    def settings(self) -> MailSettings:
        return self._settings()

    async def reply(
        self,
        binding: ChannelBinding,
        text: str,
        attachments: list[tuple[str, bytes]] | None = None,
        reply_to: str | None = None,
        subject: str | None = None,
    ) -> SentMail:
        settings = self._settings()
        if not settings.mail_from:
            log.error("mail to %s not sent: AIOS_MAIL_FROM is not set", binding.address)
            return SentMail(ok=False, detail="AIOS_MAIL_FROM is not set")
        sent = await self._api(settings).send(
            OutgoingMail(
                to=binding.address,
                sender=settings.mail_from,
                subject=subject or self._threading.subject(binding),
                text=text,
                reply_to=reply_to or self._reply_to(binding),
                headers=self._threading.reply_headers(binding),
                attachments=list(attachments or []),
                auto_submitted="auto-replied",
            )
        )
        if not sent.ok:
            log.error("mail to %s not sent: %s", binding.address, sent.detail)
        elif sent.message_id:
            await self._threading.remember(binding, sent.message_id, MailDirection.OUTBOUND)
        return sent

    def _reply_to(self, binding: ChannelBinding) -> str | None:
        first = next(iter(self._threading.history(binding)), None)
        return first.reply_to if first is not None and first.reply_to else None

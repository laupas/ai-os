import asyncio
import logging
from collections.abc import Awaitable, Callable

from aios.channels.mail.inbound_mail_queue import InboundMailQueue
from aios.channels.mail.mail_source import MailSource
from aios.channels.mail.received_mail import ReceivedMail
from aios.channels.mail.resend_mail_api import ResendMailApi

log = logging.getLogger(__name__)


class ResendMailSource(MailSource):
    """Mail received by Resend: the webhook route puts each announced id on the
    queue, and this fetches the mail (raw message and authentication results)
    and hands it on, one at a time."""

    RETRY_SECONDS = (5, 30, 120)

    def __init__(self, queue: InboundMailQueue, api: ResendMailApi) -> None:
        self._queue = queue
        self._api = api

    async def run(self, on_mail: Callable[[ReceivedMail], Awaitable[None]]) -> None:
        while True:
            email_id = await self._queue.take()
            mail = await self._fetch(email_id)
            if mail is None:
                continue
            try:
                await on_mail(mail)
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("mail %s could not be handled", email_id)

    async def _fetch(self, email_id: str) -> ReceivedMail | None:
        for wait in (*self.RETRY_SECONDS, None):
            try:
                return await self._api.received(email_id)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                if wait is None:
                    log.error("mail %s could not be fetched from Resend: %s", email_id, exc)
                    return None
                log.warning("mail %s not fetched yet (%s); again in %ss", email_id, exc, wait)
                await asyncio.sleep(wait)
        return None

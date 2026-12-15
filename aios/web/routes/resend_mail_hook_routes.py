import json
import logging
from collections import OrderedDict
from collections.abc import Callable

from aiohttp import web

from aios.channels.mail.inbound_mail_queue import InboundMailQueue
from aios.channels.mail.mail_settings import MailSettings
from aios.channels.mail.svix_signature import SvixSignature
from aios.web.web_routes import WebRoutes

log = logging.getLogger(__name__)

MAX_BODY = 1024 * 1024
REMEMBERED = 2000


class ResendMailHookRoutes(WebRoutes):
    """`POST /hooks/mail/resend`: Resend announcing a received mail
    (`email.received`). Like every `/hooks/` route it needs no console sign-in and
    proves the caller itself: the body must carry Resend's signature under the
    webhook's signing secret, made within the last five minutes, and a delivery
    already seen (`svix-id`) is acknowledged and dropped.

    The announcement holds only the mail's id; the mail channel fetches the mail
    from Resend's API, so nothing in this body is taken as the mail itself. A bad
    signature, or receiving switched off, answers 404, which the rate limiter
    counts against the caller."""

    def __init__(
        self,
        queue: InboundMailQueue,
        settings: Callable[[], MailSettings],
        is_on: Callable[[], bool],
    ) -> None:
        self._queue = queue
        self._settings = settings
        self._is_on = is_on
        self._seen: OrderedDict[str, None] = OrderedDict()

    def register(self, app: web.Application) -> None:
        app.router.add_post("/hooks/mail/resend", self._receive)

    async def _receive(self, request: web.Request) -> web.Response:
        settings = self._settings()
        if not self._is_on() or not settings.inbound or settings.webhook_secret is None:
            raise web.HTTPNotFound()
        if request.content_length is not None and request.content_length > MAX_BODY:
            raise web.HTTPRequestEntityTooLarge(
                max_size=MAX_BODY, actual_size=request.content_length
            )
        body = await request.content.read(MAX_BODY + 1)
        if len(body) > MAX_BODY:
            raise web.HTTPRequestEntityTooLarge(max_size=MAX_BODY, actual_size=len(body))
        delivery = request.headers.get("svix-id", "")
        try:
            signature = SvixSignature(settings.webhook_secret)
        except ValueError:
            log.error("RESEND_WEBHOOK_SECRET is not a valid signing secret")
            raise web.HTTPNotFound() from None
        if not delivery or not signature.valid(
            delivery,
            request.headers.get("svix-timestamp", ""),
            request.headers.get("svix-signature", ""),
            body,
        ):
            log.warning("mail webhook: bad or missing signature")
            raise web.HTTPNotFound()
        if delivery in self._seen:
            return web.json_response({"ok": True, "duplicate": True})
        try:
            event = json.loads(body)
        except ValueError:
            raise web.HTTPBadRequest(text="not JSON") from None
        if not isinstance(event, dict) or event.get("type") != "email.received":
            return web.json_response({"ok": True, "ignored": True})
        data = event.get("data") or {}
        email_id = str(data.get("email_id") or data.get("id") or "")
        if not email_id or len(email_id) > 100:
            raise web.HTTPBadRequest(text="no email id")
        if not self._queue.offer(email_id):
            raise web.HTTPServiceUnavailable(text="too many mails waiting")
        self._seen[delivery] = None
        while len(self._seen) > REMEMBERED:
            self._seen.popitem(last=False)
        return web.json_response({"ok": True})

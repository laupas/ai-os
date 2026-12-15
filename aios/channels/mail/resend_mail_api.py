import asyncio
import base64
import json
from typing import Any

import aiohttp

from aios.channels.mail.mail_auth_result import MailAuthResult
from aios.channels.mail.mail_authentication import MailAuthentication
from aios.channels.mail.outgoing_mail import OutgoingMail
from aios.channels.mail.received_mail import ReceivedMail
from aios.channels.mail.sent_mail import SentMail

RESEND_API = "https://api.resend.com"
MAX_RAW_BYTES = 25 * 1024 * 1024


class ResendMailApi:
    """Resend's REST API for what ai-os does with mail: send one, and fetch one
    received (its server's authentication results and the raw message). The base
    URL is a parameter so tests can stand a fake in."""

    def __init__(self, api_key: str | None, base_url: str = RESEND_API) -> None:
        self._api_key = api_key
        self._base = base_url.rstrip("/")

    async def send(self, mail: OutgoingMail, learn_id: bool = True) -> SentMail:
        """Sends `mail`, then (`learn_id`) asks Resend for the Message-ID it gave it:
        Resend sets that header itself, so it is learnt rather than chosen."""
        if not self._api_key:
            return SentMail(ok=False, detail="RESEND_API_KEY is not set")
        payload: dict[str, Any] = {
            "from": mail.sender,
            "to": [mail.to],
            "subject": mail.subject,
            "text": mail.text,
            # Machine-readable: an agent wrote it (EU AI Act, Art. 50(2)); and an
            # automatic answer, which other robots must not answer again.
            "headers": {
                "X-AI-Generated": "true",
                "Auto-Submitted": mail.auto_submitted,
                **mail.headers,
            },
        }
        if mail.reply_to:
            payload["reply_to"] = mail.reply_to
        if mail.attachments:
            payload["attachments"] = [
                {"filename": name, "content": base64.b64encode(data).decode()}
                for name, data in mail.attachments
            ]
        try:
            async with aiohttp.ClientSession(headers=self._auth()) as session:
                async with session.post(f"{self._base}/emails", json=payload) as response:
                    detail = await response.text()
                    if response.status >= 300:
                        return SentMail(ok=False, detail=detail[:500])
                    email_id = self._id_in(detail)
                message_id = (
                    await self._message_id(session, email_id) if email_id and learn_id else None
                )
                return SentMail(ok=True, detail=detail[:500], message_id=message_id)
        except aiohttp.ClientError as exc:
            return SentMail(ok=False, detail=f"Resend unreachable: {exc}")

    async def _message_id(self, session: aiohttp.ClientSession, email_id: str) -> str | None:
        for wait in (0.0, 1.0, 3.0):
            await asyncio.sleep(wait)
            try:
                async with session.get(f"{self._base}/emails/{email_id}") as response:
                    if response.status < 300:
                        found = (await response.json()).get("message_id")
                        if found:
                            return str(found).strip()
            except (aiohttp.ClientError, ValueError):
                continue
        return None

    @staticmethod
    def _id_in(detail: str) -> str | None:
        try:
            found = json.loads(detail).get("id")
        except (ValueError, AttributeError):
            return None
        return str(found) if found else None

    async def received(self, email_id: str) -> ReceivedMail:
        """The received mail `email_id`. Raises `aiohttp.ClientError` or
        `ValueError` when it cannot be had."""
        async with aiohttp.ClientSession(headers=self._auth()) as session:
            async with session.get(f"{self._base}/emails/receiving/{email_id}") as response:
                response.raise_for_status()
                document = await response.json()
        url = (document.get("raw") or {}).get("download_url")
        if not url:
            raise ValueError(f"Resend has no raw message for {email_id}")
        async with aiohttp.ClientSession() as session:  # a signed URL: no key sent along
            async with session.get(url) as response:
                response.raise_for_status()
                raw = await response.content.read(MAX_RAW_BYTES + 1)
        if len(raw) > MAX_RAW_BYTES:
            raise ValueError(f"mail {email_id} is larger than {MAX_RAW_BYTES} bytes")
        found = document.get("authentication") or {}
        to = document.get("to") or []
        return ReceivedMail(
            raw=raw,
            authentication=MailAuthentication(
                spf=MailAuthResult.read(found.get("spf")),
                dkim=MailAuthResult.read(found.get("dkim")),
                dmarc=MailAuthResult.read(found.get("dmarc")),
            ),
            recipients=[str(a) for a in to] if isinstance(to, list) else [str(to)],
            transport_id=email_id,
        )

    def _auth(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._api_key}"}

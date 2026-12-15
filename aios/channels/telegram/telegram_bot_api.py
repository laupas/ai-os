import json
from typing import Any

import aiohttp

from aios.channels.telegram.telegram_api_error import TelegramApiError

TELEGRAM_API = "https://api.telegram.org"
POLL_SECONDS = 30


class TelegramBotApi:
    """The Telegram Bot API calls ai-os makes, over plain HTTPS. The token is part
    of every URL, so nothing here puts a URL or an aiohttp error into a message:
    `redact` takes it out of anything that might be logged. The base URL is a
    parameter so tests can stand a fake in."""

    def __init__(self, token: str, base_url: str = TELEGRAM_API) -> None:
        self._token = token
        self._base = base_url.rstrip("/")

    def redact(self, text: str) -> str:
        return text.replace(self._token, "<token>") if self._token else text

    async def call(self, method: str, wait: float = 30, **params: Any) -> Any:
        """`wait`: how long the call may take (a long poll's own timeout plus a margin)."""
        payload = {k: v for k, v in params.items() if v is not None}
        try:
            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=wait + 15)
            ) as session:
                async with session.post(
                    f"{self._base}/bot{self._token}/{method}", json=payload
                ) as response:
                    body = await response.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as exc:
            raise TelegramApiError(0, self.redact(f"{type(exc).__name__}: {exc}")) from None
        if not isinstance(body, dict) or not body.get("ok"):
            body = body if isinstance(body, dict) else {}
            raise TelegramApiError(
                int(body.get("error_code") or 0), self.redact(str(body.get("description")))
            )
        return body.get("result")

    async def get_me(self) -> dict[str, Any]:
        return await self.call("getMe")

    async def get_updates(self, offset: int | None) -> list[dict[str, Any]]:
        return await self.call(
            "getUpdates",
            wait=POLL_SECONDS,
            offset=offset,
            timeout=POLL_SECONDS,
            allowed_updates=["message", "callback_query"],
        )

    async def send_message(
        self,
        chat_id: str,
        text: str,
        reply_to: int | None = None,
        thread_id: int | None = None,
        keyboard: list[list[dict[str, str]]] | None = None,
        html: bool = True,
    ) -> dict[str, Any]:
        return await self.call(
            "sendMessage",
            chat_id=chat_id,
            text=text,
            parse_mode="HTML" if html else None,
            message_thread_id=thread_id,
            reply_parameters={"message_id": reply_to, "allow_sending_without_reply": True}
            if reply_to
            else None,
            reply_markup={"inline_keyboard": keyboard} if keyboard is not None else None,
            link_preview_options={"is_disabled": True},
        )

    async def edit_message_text(
        self,
        chat_id: str,
        message_id: int,
        text: str,
        keyboard: list[list[dict[str, str]]] | None = None,
    ) -> None:
        await self.call(
            "editMessageText",
            chat_id=chat_id,
            message_id=message_id,
            text=text,
            parse_mode="HTML",
            reply_markup={"inline_keyboard": keyboard or []},
        )

    async def answer_callback_query(self, query_id: str, text: str | None = None) -> None:
        await self.call(
            "answerCallbackQuery", callback_query_id=query_id, text=text, show_alert=bool(text)
        )

    async def file_url(self, file_id: str) -> str:
        """Where to download a file someone sent; the URL carries the token, so it
        goes only to Telegram and is never logged."""
        found = await self.call("getFile", file_id=file_id)
        return f"{self._base}/file/bot{self._token}/{found['file_path']}"

    async def send_document(
        self,
        chat_id: str,
        name: str,
        data: bytes,
        caption: str = "",
        thread_id: int | None = None,
        reply_to: int | None = None,
    ) -> None:
        form = aiohttp.FormData()
        form.add_field("chat_id", chat_id)
        if caption:
            form.add_field("caption", caption[:1024])
        if thread_id:
            form.add_field("message_thread_id", str(thread_id))
        if reply_to:
            form.add_field(
                "reply_parameters",
                json.dumps({"message_id": reply_to, "allow_sending_without_reply": True}),
            )
        form.add_field("document", data, filename=name)
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self._base}/bot{self._token}/sendDocument", data=form
                ) as response:
                    body = await response.json(content_type=None)
        except (aiohttp.ClientError, ValueError) as exc:
            raise TelegramApiError(0, self.redact(f"{type(exc).__name__}: {exc}")) from None
        if not isinstance(body, dict) or not body.get("ok"):
            raise TelegramApiError(0, self.redact(str(body)))

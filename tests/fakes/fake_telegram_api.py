import asyncio
from typing import Any

from aios.channels.telegram.telegram_api_error import TelegramApiError
from aios.channels.telegram.telegram_bot_api import TelegramBotApi


class FakeTelegramApi(TelegramBotApi):
    """The Bot API in memory: updates are queued with `deliver`, every call is
    recorded, and a sent message gets the next message id. `files` maps file ids
    to bytes, served through `file_url` as `fake-file:<id>`."""

    def __init__(self, fail_polls: int = 0, reject_html: bool = False) -> None:
        super().__init__("123:SECRET")
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.documents: list[tuple[str, str, bytes]] = []
        self.files: dict[str, bytes] = {}
        self._updates: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._fail_polls = fail_polls
        self._reject_html = reject_html
        self._next_id = 1000
        self._update_id = 0
        self.polled = asyncio.Event()

    def deliver(self, **update: Any) -> None:
        self._update_id += 1
        self._updates.put_nowait({"update_id": self._update_id, **update})

    async def call(self, method: str, wait: float = 30, **params: Any) -> Any:
        self.calls.append((method, params))
        if method == "getMe":
            return {"id": 42, "username": "aios_bot", "is_bot": True}
        if method == "getUpdates":
            self.polled.set()
            if self._fail_polls:
                self._fail_polls -= 1
                raise TelegramApiError(409, "Conflict: terminated by other getUpdates request")
            update = await self._updates.get()
            return [update]
        if method == "sendMessage":
            if self._reject_html and params.get("parse_mode") == "HTML":
                raise TelegramApiError(400, "Bad Request: can't parse entities")
            self._next_id += 1
            return {"message_id": self._next_id, "chat": {"id": params["chat_id"]}}
        if method == "getFile":
            return {"file_path": params["file_id"]}
        return True

    async def file_url(self, file_id: str) -> str:
        return f"fake-file:{file_id}"

    async def send_document(self, chat_id, name, data, caption="", thread_id=None, reply_to=None):
        self.documents.append((chat_id, name, data))

    def sent(self, method: str = "sendMessage") -> list[dict[str, Any]]:
        return [params for name, params in self.calls if name == method]

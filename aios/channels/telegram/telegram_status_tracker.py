import html
import logging

from aios.channels.telegram.telegram_api_error import TelegramApiError
from aios.channels.telegram.telegram_bot_api import TelegramBotApi
from aios.channels.telegram.telegram_keyboards import TelegramKeyboards
from aios.channels.telegram.telegram_threads import TelegramThreads
from aios.entities.conversations.channel_binding import ChannelBinding

log = logging.getLogger(__name__)

MAX_LINES = 12


class TelegramStatusTracker:
    """One status message per running turn, edited in place as the agent works,
    with a Stop button while it runs. It also knows which conversation a status
    message belongs to, for that button."""

    def __init__(self, api: TelegramBotApi, threads: TelegramThreads) -> None:
        self._api = api
        self._threads = threads
        self._messages: dict[tuple[str, str], tuple[int, list[str]]] = {}
        self._bindings: dict[tuple[str, int], ChannelBinding] = {}

    async def add(self, binding: ChannelBinding, line: str) -> None:
        key = (binding.address, binding.thread)
        message_id, lines = self._messages.get(key, (0, []))
        if lines and lines[-1] == line:
            return
        lines = [*lines, line][-MAX_LINES:]
        text = self._text(lines, running=True)
        try:
            if message_id:
                await self._api.edit_message_text(
                    binding.address, message_id, text, TelegramKeyboards.stop()
                )
            else:
                sent = await self._api.send_message(
                    binding.address,
                    text,
                    reply_to=TelegramThreads.root(binding),
                    thread_id=TelegramThreads.topic_id(binding),
                    keyboard=TelegramKeyboards.stop(),
                )
                message_id = int(sent["message_id"])
                self._bindings[(binding.address, message_id)] = binding
                self._threads.remember(binding, message_id)
        except TelegramApiError as exc:
            log.warning("telegram status update failed: %s", exc)
        self._messages[key] = (message_id, lines)

    async def finish(self, binding: ChannelBinding) -> None:
        message_id, lines = self._messages.pop((binding.address, binding.thread), (0, []))
        if not message_id:
            return
        self._bindings.pop((binding.address, message_id), None)
        try:
            await self._api.edit_message_text(
                binding.address, message_id, self._text(lines, running=False), []
            )
        except TelegramApiError as exc:
            log.warning("telegram status update failed: %s", exc)

    def binding_of(self, chat: str, message_id: int) -> ChannelBinding | None:
        return self._bindings.get((chat, message_id))

    @staticmethod
    def _text(lines: list[str], running: bool) -> str:
        head = "⏳ Working…" if running else "✅ Done"
        return "\n".join([f"<b>{head}</b>", *(f"· {html.escape(line)}" for line in lines)])

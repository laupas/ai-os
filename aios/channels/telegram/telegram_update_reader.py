import re
from collections.abc import Callable
from typing import Any

from aios.channels.telegram.telegram_threads import TelegramThreads
from aios.conversations.attachment import Attachment
from aios.conversations.inbound_message import InboundMessage
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.channel_account import ChannelAccount

FILE = "tg-file:"
"""An attachment's `url` before it is resolved: Telegram gives a file id, and the
download URL (which carries the token) is asked for only when it is needed."""


class TelegramUpdateReader:
    """Turns a Telegram message into an `InboundMessage`, or None when it is not for
    ai-os: from a bot, a service message, or in a group without mentioning the bot
    or replying in one of its conversations. The sender is the numeric user id,
    never the @username, which its owner can change at will."""

    def __init__(
        self,
        bot_id: int,
        bot_username: str,
        threads: TelegramThreads,
        is_known: Callable[[ChannelBinding], bool] = lambda binding: False,
    ) -> None:
        self._bot_id = bot_id
        self._mention = re.compile(rf"@{re.escape(bot_username)}\b", re.IGNORECASE)
        self._threads = threads
        self._is_known = is_known

    def read(self, message: dict[str, Any]) -> InboundMessage | None:
        sender = message.get("from") or {}
        if not sender.get("id") or sender.get("is_bot"):
            return None
        chat = message.get("chat") or {}
        chat_id = str(chat.get("id"))
        text = str(message.get("text") or message.get("caption") or "")
        attachments = self._attachments(message)
        if not text and not attachments:
            return None
        reply = message.get("reply_to_message") or {}
        reply_to = reply.get("message_id")
        if chat.get("type") == "private":
            binding = self._threads.private(chat_id, reply_to)
        elif message.get("is_topic_message") and message.get("message_thread_id"):
            binding = TelegramThreads.topic(chat_id, int(message["message_thread_id"]))
            if not self._mention.search(text) and not self._is_known(binding):
                return None
        else:
            known = self._threads.group_thread_of(chat_id, reply_to)
            to_bot = (reply.get("from") or {}).get("id") == self._bot_id
            if not self._mention.search(text) and known is None and not to_bot:
                return None
            binding = self._threads.group(chat_id, int(message["message_id"]), reply_to)
        self._threads.remember(binding, int(message["message_id"]))
        return InboundMessage(
            binding=binding,
            sender=ChannelAccount(channel="telegram", address=str(sender["id"])),
            text=self._mention.sub("", text).strip(),
            attachments=attachments,
        )

    @staticmethod
    def _attachments(message: dict[str, Any]) -> list[Attachment]:
        found: list[Attachment] = []
        photos = message.get("photo") or []
        if photos:
            largest = max(photos, key=lambda p: p.get("file_size") or p.get("width", 0))
            found.append(
                Attachment(name="photo.jpg", mime_type="image/jpeg", url=FILE + largest["file_id"])
            )
        for kind, default_name, default_type in (
            ("voice", "voice.ogg", "audio/ogg"),
            ("audio", "audio.mp3", "audio/mpeg"),
            ("document", "document", "application/octet-stream"),
        ):
            item = message.get(kind)
            if item and item.get("file_id"):
                found.append(
                    Attachment(
                        name=str(item.get("file_name") or default_name),
                        mime_type=str(item.get("mime_type") or default_type),
                        url=FILE + str(item["file_id"]),
                    )
                )
        return found

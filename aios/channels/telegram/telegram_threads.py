from aios.entities.conversations.channel_binding import ChannelBinding

CHANNEL = "telegram"
CHAT = "chat"
REMEMBERED = 5000


class TelegramThreads:
    """Maps Telegram chats to bindings and back. `address` is the chat id.

    - A private chat is one conversation (thread `chat`) until `/new` or a run
      starts another (`chat-<message id>`); that is remembered only while ai-os
      runs. Replying to an earlier message goes back to its conversation.
    - In a group, each message that mentions the bot starts a conversation
      (`m-<message id>`); a reply to a message of it continues it.
    - In a forum's topic, the topic is the conversation (`topic-<thread id>`).

    Message ids are remembered per chat, the last `REMEMBERED` of them."""

    def __init__(self) -> None:
        self._current: dict[str, str] = {}
        self._messages: dict[tuple[str, int], str] = {}

    def private(self, chat: str, reply_to: int | None) -> ChannelBinding:
        thread = self._messages.get((chat, reply_to)) if reply_to else None
        if thread is not None:
            self._current[chat] = thread
        return self._binding(chat, self._current.get(chat, CHAT))

    def restart(self, chat: str, message_id: int) -> ChannelBinding:
        thread = f"{CHAT}-{message_id}"
        self._current[chat] = thread
        return self._binding(chat, thread)

    def group(self, chat: str, message_id: int, reply_to: int | None) -> ChannelBinding:
        thread = self._messages.get((chat, reply_to)) if reply_to else None
        return self._binding(chat, thread or f"m-{message_id}")

    def group_thread_of(self, chat: str, reply_to: int | None) -> str | None:
        """The conversation a group message replying to `reply_to` belongs to."""
        return self._messages.get((chat, reply_to)) if reply_to else None

    @staticmethod
    def topic(chat: str, thread_id: int) -> ChannelBinding:
        return ChannelBinding(channel=CHANNEL, address=chat, thread=f"topic-{thread_id}")

    def remember(self, binding: ChannelBinding, message_id: int) -> None:
        self._messages[(binding.address, message_id)] = binding.thread
        while len(self._messages) > REMEMBERED:
            del self._messages[next(iter(self._messages))]

    @staticmethod
    def topic_id(binding: ChannelBinding) -> int | None:
        """The forum topic to post into, if the binding is one."""
        if binding.thread.startswith("topic-"):
            return int(binding.thread.removeprefix("topic-"))
        return None

    @staticmethod
    def root(binding: ChannelBinding) -> int | None:
        """The message a group conversation started at, to reply to it."""
        if binding.thread.startswith("m-"):
            return int(binding.thread.removeprefix("m-"))
        return None

    @staticmethod
    def _binding(chat: str, thread: str) -> ChannelBinding:
        return ChannelBinding(channel=CHANNEL, address=chat, thread=thread)

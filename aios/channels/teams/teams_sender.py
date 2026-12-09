import logging
from collections.abc import Callable

from aios.channels.thread_starter import ThreadStarter
from aios.entities.users.channel_account import ChannelAccount
from aios.messaging.delivery_result import DeliveryResult
from aios.messaging.message_sender import MessageSender

log = logging.getLogger(__name__)


class TeamsSender(MessageSender):
    """Sends to a user's personal chat with the bot, through the running Teams
    channel (`starter`, made on first use: there is one bot connection, shared with
    the chat). Each message opens a new conversation there; its binding comes back
    in the result, so a reply continues it. Needs the app installed for the user."""

    def __init__(self, starter: Callable[[], ThreadStarter]) -> None:
        self._starter = starter

    @property
    def name(self) -> str:
        return "teams"

    async def send(
        self, account: ChannelAccount, text: str, subject: str | None = None
    ) -> DeliveryResult:
        body = f"**{subject}**\n\n{text}" if subject else text
        try:
            binding = await self._starter().start_thread(account.address, body)
        except Exception as exc:
            log.warning("teams message to %s failed: %s", account.address, exc)
            return DeliveryResult(ok=False, detail=str(exc)[:500] or type(exc).__name__)
        return DeliveryResult(ok=True, detail=binding.thread, binding=binding)

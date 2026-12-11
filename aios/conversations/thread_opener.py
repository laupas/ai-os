import logging

from aios.channels.channel_directory import ChannelDirectory
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.user import User

log = logging.getLogger(__name__)


class ThreadOpener:
    """Opens a new thread for a user on every enabled channel that can start one
    and where the user has an account (a Slack DM, the web console): the places a
    conversation nobody wrote into first (a trigger's run, an agent's start) lives."""

    def __init__(self, channels: ChannelDirectory) -> None:
        self._channels = channels

    async def open(self, user: User, title: str) -> list[ChannelBinding]:
        bindings = []
        for channel in self._channels.enabled():
            starter = self._channels.thread_starter_for(channel.name)
            account = user.account_for(channel.name)
            if starter is None or account is None:
                continue
            try:
                bindings.append(await starter.start_thread(account.address, title))
            except Exception:
                log.exception("%s: could not open a thread on %s", title, channel.name)
        return bindings

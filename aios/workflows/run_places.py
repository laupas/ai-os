import logging

from aios.channels.channel_directory import ChannelDirectory
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.user import User

log = logging.getLogger(__name__)

WEB = "web"


class RunPlaces:
    """Where a workflow run's conversations live.

    Quietly, in the web console only, as long as there is nothing to ask or tell:
    an agent step's turn, and the run's own conversation. When a question or a
    failure has to reach the user, the run's conversation is opened wherever they
    can be reached, as a trigger's run is (their Slack DM, ...).
    """

    def __init__(self, channels: ChannelDirectory) -> None:
        self._channels = channels

    async def quiet(self, user: User, title: str) -> ChannelBinding | None:
        """A new place in the web console; None when the console is off."""
        if WEB not in self._channels.names():
            return None
        starter = self._channels.thread_starter_for(WEB)
        if starter is None:
            return None
        account = user.account_for(WEB)
        address = account.address if account is not None else f"workflow:{user.id}"
        return await starter.start_thread(address, title)

    async def reach(
        self, user: User, title: str, skip: list[str] | None = None
    ) -> list[ChannelBinding]:
        """A new thread on every channel that can start one and where the user has
        an account, except the channels in `skip`."""
        bindings = []
        for channel in self._channels.enabled():
            if channel.name in (skip or []):
                continue
            starter = self._channels.thread_starter_for(channel.name)
            account = user.account_for(channel.name)
            if starter is None or account is None:
                continue
            try:
                bindings.append(await starter.start_thread(account.address, title))
            except Exception:
                log.exception("workflow: could not open a thread on %s", channel.name)
        return bindings

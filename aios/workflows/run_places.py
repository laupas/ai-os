from aios.channels.channel_directory import ChannelDirectory
from aios.conversations.thread_opener import ThreadOpener
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.reach_kind import ReachKind
from aios.entities.users.user import User

WEB = "web"


class RunPlaces:
    """Where a workflow run's conversations live.

    Quietly, in the web console only, as long as there is nothing to ask or tell:
    an agent step's turn, and the run's own conversation. When a question or a
    failure has to reach the user, the run's conversation is opened where they chose
    to get questions (`Reach.questions`; by default wherever they can be reached).
    """

    def __init__(self, channels: ChannelDirectory) -> None:
        self._channels = channels
        self._threads = ThreadOpener(channels)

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
        """A new thread on the channels the user chose for questions (`Reach`), each
        one that can start one and where they have an account, except those in `skip`."""
        return await self._threads.open(user, title, kind=ReachKind.QUESTIONS, skip=skip)

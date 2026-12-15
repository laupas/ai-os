from aios.channels.channel_directory import ChannelDirectory
from aios.conversations.thread_opener import ThreadOpener
from aios.entities.users.reach_kind import ReachKind
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.users.default_groups import DefaultGroups


class OwnerNotice:
    """A direct message to every owner, on the channels each chose for ai-os's own
    notices (`Reach.system`; by default every enabled channel that can open a
    conversation and that they have an account on). Best effort: a channel that
    fails is logged and the others still get it."""

    def __init__(self, users: Collection[User], channels: ChannelDirectory) -> None:
        self._users = users
        self._threads = ThreadOpener(channels)

    async def send(self, text: str) -> None:
        owners = self._users.filter(lambda u: DefaultGroups.OWNER in u.group_ids)
        for owner in owners:
            await self._threads.open(owner, text, kind=ReachKind.SYSTEM)

from aios.channels.channel_directory import ChannelDirectory
from aios.channels.owner_notice import OwnerNotice
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.store.store_update_notifier import StoreUpdateNotifier


class OwnerStoreUpdateNotifier(StoreUpdateNotifier):
    """Tells each owner, where they chose to get ai-os's own notices, as the
    startup notice does (`OwnerNotice`)."""

    def __init__(self, users: Collection[User], channels: ChannelDirectory) -> None:
        self._owners = OwnerNotice(users, channels)

    async def notify(self, text: str) -> None:
        await self._owners.send(text)

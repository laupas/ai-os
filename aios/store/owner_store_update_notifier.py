import logging

from aios.channels.channel_directory import ChannelDirectory
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.store.store_update_notifier import StoreUpdateNotifier
from aios.users.default_groups import DefaultGroups

log = logging.getLogger(__name__)


class OwnerStoreUpdateNotifier(StoreUpdateNotifier):
    """Opens a conversation with each owner on every enabled channel that can start
    one and that they have an account on, as the startup notice does."""

    def __init__(self, users: Collection[User], channels: ChannelDirectory) -> None:
        self._users = users
        self._channels = channels

    async def notify(self, text: str) -> None:
        owners = self._users.filter(lambda u: DefaultGroups.OWNER in u.group_ids)
        for channel in self._channels.enabled():
            starter = self._channels.thread_starter_for(channel.name)
            if starter is None:
                continue
            for owner in owners:
                account = owner.account_for(channel.name)
                if account is None:
                    continue
                try:
                    await starter.start_thread(account.address, text)
                except Exception:
                    log.exception(
                        "store updates: telling %s on %s failed", owner.name, channel.name
                    )

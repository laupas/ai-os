from aios.entities.embeds.embed import Embed
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.user import User
from aios.storage.collection import Collection

CHANNEL = "embed"


class GuestAccounts:
    """Gives an anonymous embed's guest user the account its visitors write from,
    `embed:<embed id>`, so the gateway knows who they are, and takes that account
    from anyone else. It opens nothing else: no login reads `embed` accounts."""

    def __init__(self, users: Collection[User]) -> None:
        self._users = users

    @staticmethod
    def account(embed: Embed) -> ChannelAccount:
        return ChannelAccount(channel=CHANNEL, address=embed.id)

    async def assign(self, embed: Embed) -> None:
        """After `embed` was saved: only its guest user (if any) has its account."""
        account = self.account(embed)
        guest = embed.guest_user if embed.anonymous else None
        for user in self._users.all():
            has = user.has_account(account.channel, account.address)
            if user.id == guest and not has:
                await self._users.put(
                    user.model_copy(update={"accounts": [*user.accounts, account]})
                )
            elif user.id != guest and has:
                kept = [a for a in user.accounts if a != account]
                await self._users.put(user.model_copy(update={"accounts": kept}))

    async def remove(self, embed_id: str) -> None:
        for user in self._users.all():
            kept = [
                a for a in user.accounts if not (a.channel == CHANNEL and a.address == embed_id)
            ]
            if len(kept) != len(user.accounts):
                await self._users.put(user.model_copy(update={"accounts": kept}))

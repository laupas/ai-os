from aios.entities.users.user import User
from aios.messaging.sender_directory import SenderDirectory


class MessageRoutes:
    """Which way a message to a user goes out (`send_message`): the one its sender
    named, if the user has an account there; else the one the user chose
    (`Reach.messages`), else the first enabled way that reaches them. None: no way."""

    def __init__(self, senders: SenderDirectory | None = None) -> None:
        self._senders = senders

    def via(self, user: User, named: str | None) -> str | None:
        if named:
            return named if user.account_for(named) is not None else None
        ways = self.ways(user)
        chosen = [name for name in user.reach.messages or [] if name in ways]
        return (chosen or ways or [None])[0]

    def ways(self, user: User) -> list[str]:
        """The enabled ways a message reaches them, in the configured order."""
        names = self._senders.names() if self._senders else [a.channel for a in user.accounts]
        return [name for name in names if user.account_for(name) is not None]

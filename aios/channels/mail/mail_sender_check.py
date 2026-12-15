from collections.abc import Callable

from aios.channels.mail.parsed_mail import ParsedMail
from aios.channels.mail.received_mail import ReceivedMail
from aios.channels.mail.sender_verdict import SenderVerdict
from aios.config.mail_config import MailConfig
from aios.entities.mail.hold_reason import HoldReason
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.users.account_index import AccountIndex
from aios.users.authorizer import Authorizer


class MailSenderCheck:
    """Who sent a mail, as far as ai-os believes it: exactly one From address,
    proven by the receiving server's check that `mail.require` asks for, and a user
    with that address as a `mail` account and the chat right. A From header alone
    proves nothing; anyone can write any address there."""

    def __init__(
        self, users: Collection[User], authorizer: Authorizer, config: Callable[[], MailConfig]
    ) -> None:
        self._users = users
        self._authorizer = authorizer
        self._config = config

    def check(self, received: ReceivedMail, mail: ParsedMail) -> SenderVerdict:
        if len(mail.senders) != 1:
            return SenderVerdict(reason=HoldReason.MALFORMED, detail="not exactly one sender")
        requirement = self._config().require
        if not received.authentication.satisfies(requirement):
            return SenderVerdict(
                reason=HoldReason.NOT_AUTHENTICATED,
                detail=f"{requirement} did not pass ({received.authentication.summary()})",
            )
        user = self.user_of(mail.sender)
        if user is None:
            return SenderVerdict(reason=HoldReason.UNKNOWN_SENDER, detail=mail.sender)
        return SenderVerdict(user=user)

    def user_of(self, address: str) -> User | None:
        """The user with `address` as a mail account and the chat right."""
        address = address.lower()
        user = AccountIndex.user_of(self._users, "mail", address)
        if user is None:  # an address typed with capitals under Settings → Users
            user = next(
                (
                    u
                    for u in self._users.all()
                    if any(a.channel == "mail" and a.address.lower() == address for a in u.accounts)
                ),
                None,
            )
        return user if self._authorizer.has(user, Permission.CHAT) else None

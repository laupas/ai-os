import logging

from aios.conversations.thread_opener import ThreadOpener
from aios.entities.users.reach_kind import ReachKind
from aios.entities.users.right_activation import RightActivation
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.users.authorizer import Authorizer

log = logging.getLogger(__name__)


class ActivationNotifier:
    """Tells everyone else who could switch on one of the same powerful rights that
    someone did, and why: nobody holds them unnoticed. Best effort: a channel that
    fails does not undo the activation, which is audited anyway."""

    def __init__(
        self, users: Collection[User], authorizer: Authorizer, threads: ThreadOpener
    ) -> None:
        self._users = users
        self._authorizer = authorizer
        self._threads = threads

    async def activated(self, by: User, activation: RightActivation) -> None:
        rights = ", ".join(sorted(activation.permissions))
        until = activation.ends_at.strftime("%Y-%m-%d %H:%M UTC")
        text = f"{by.name} switched on {rights} until {until}: {activation.reason}"
        for user in self._users.all():
            if user.id == by.id or not self._authorizer.activatable(user) & activation.permissions:
                continue
            try:
                await self._threads.open(user, text, kind=ReachKind.SYSTEM)
            except Exception:
                log.exception("could not tell %s of an activation", user.id)

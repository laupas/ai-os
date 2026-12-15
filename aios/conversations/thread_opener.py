import logging

from aios.channels.channel_directory import ChannelDirectory
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.reach import Reach
from aios.entities.users.user import User

log = logging.getLogger(__name__)


class ThreadOpener:
    """Opens a new thread for a user on the enabled channels that can start one and
    where the user has an account (a Slack DM, the web console): the places a
    conversation nobody wrote into first (a trigger's run, an agent's start) lives.

    Which of them is the user's choice (`Reach`); `channels` overrides it for one
    run (a trigger's own). When none of the chosen ones can reach the user, every
    one is used, so a run is never lost."""

    def __init__(self, channels: ChannelDirectory) -> None:
        self._channels = channels

    async def open(
        self,
        user: User,
        title: str,
        channels: list[str] | None = None,
        *,
        questions: bool = False,
        skip: list[str] | None = None,
    ) -> list[ChannelBinding]:
        """`questions`: the conversation asks the user something (a workflow), so their
        choice for questions applies instead of the one for runs. `skip`: channels
        that already have the conversation; left out after the choice is made."""
        choice = channels if channels is not None else self.choice(user, questions)
        reachable = self.reachable(user)
        chosen = [name for name in reachable if Reach.includes(choice, name)] or reachable
        bindings = []
        for name in [n for n in chosen if n not in (skip or [])]:
            starter = self._channels.thread_starter_for(name)
            account = user.account_for(name)
            assert starter is not None and account is not None
            try:
                bindings.append(await starter.start_thread(account.address, title))
            except Exception:
                log.exception("%s: could not open a thread on %s", title, name)
        return bindings

    def starting(self) -> list[str]:
        """The enabled channels that can start a thread."""
        return [
            channel.name
            for channel in self._channels.enabled()
            if self._channels.thread_starter_for(channel.name) is not None
        ]

    def reachable(self, user: User) -> list[str]:
        """The enabled channels that can start a thread and that the user has an account on."""
        return [name for name in self.starting() if user.account_for(name) is not None]

    @staticmethod
    def choice(user: User, questions: bool = False) -> list[str] | None:
        return user.reach.questions if questions else user.reach.runs

from abc import ABC, abstractmethod

from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.user import User


class AgentStarter(ABC):
    """Starts an agent in a conversation of its own, for `run_agent`."""

    @abstractmethod
    async def start(
        self, agent: str, user: User, prompt: str, started_from: str
    ) -> list[ChannelBinding]:
        """Opens a new conversation of `agent` for `user` and runs `prompt` there in
        the background, as `user`; `started_from` is the conversation asking.
        Answers where it was opened; empty if the user
        cannot be reached on any channel, and then nothing runs."""

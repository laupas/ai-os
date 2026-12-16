from abc import ABC, abstractmethod

from aios.conversations.turn_answer import TurnAnswer
from aios.entities.artifacts.artifact import Artifact
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.user import User


class TurnAsker(ABC):
    """Runs a turn for code that needs its reply, e.g. a workflow's agent step."""

    @abstractmethod
    async def ask(
        self,
        user: User,
        binding: ChannelBinding,
        text: str,
        agent: str | None = None,
        workflow: str | None = None,
        title: str | None = None,
        documents: list[Artifact] | None = None,
        trigger_id: str | None = None,
    ) -> TurnAnswer:
        """Runs `text` as a turn of the conversation at `binding` (made if new, for
        `agent`, titled `title`) and returns the reply. Raises `TurnFailedError`
        when the turn fails or is stopped. `workflow` and `trigger_id` name the
        workflow or trigger it is for, for the statistics. `documents` are PDFs,
        already kept, the agent reads with `text`."""

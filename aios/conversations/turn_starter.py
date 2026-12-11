from abc import ABC, abstractmethod

from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.user import User


class TurnStarter(ABC):
    """Runs a turn that did not come in as a chat message, e.g. a prompt started by a trigger."""

    @abstractmethod
    async def start_turn(
        self,
        user: User,
        bindings: list[ChannelBinding],
        text: str,
        agent: str | None = None,
        trigger_id: str | None = None,
        team_ids: list[str] | None = None,
        started_from: str | None = None,
    ) -> None:
        """Opens one conversation in all of `bindings` (the first is where the turn
        counts as asked from) and runs `text` there. `text` is not shown as if the
        user had written it. `agent` answers instead of the orchestrator;
        `trigger_id` names the trigger that started it, for the statistics;
        `team_ids` are teams the conversation is shared with from the start;
        `started_from` is the conversation whose `run_agent` started it."""

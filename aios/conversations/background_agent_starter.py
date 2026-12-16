import asyncio
import logging
from collections.abc import Callable

from aios.config.icons_config import IconsConfig
from aios.conversations.thread_opener import ThreadOpener
from aios.conversations.turn_starter import TurnStarter
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.tools.agent_starter import AgentStarter

log = logging.getLogger(__name__)


class BackgroundAgentStarter(AgentStarter):
    """Starts an agent like a trigger run: a new conversation where the user chose
    to get runs (`ThreadOpener`), the turn running in the background. The
    prompt says which agent started it; the conversation keeps where from
    (`Conversation.started_from`)."""

    def __init__(
        self,
        threads: ThreadOpener,
        turns: TurnStarter,
        conversations: Collection[Conversation],
        icons: Callable[[], IconsConfig] = IconsConfig,
    ) -> None:
        self._threads = threads
        self._turns = turns
        self._conversations = conversations
        self._icons = icons
        self._running: set[asyncio.Task[object]] = set()

    async def start(
        self, agent: str, user: User, prompt: str, started_from: str
    ) -> list[ChannelBinding]:
        bindings = await self._threads.open(user, self._icons().mark("background_agent") + agent)
        if not bindings:
            return []
        origin = self._conversations.get(started_from)
        caller = (origin.agent if origin else None) or "orchestrator"
        text = f"The agent {caller} started this conversation with this task:\n\n{prompt}"
        task = asyncio.create_task(
            self._turns.start_turn(user, bindings, text, agent, started_from=started_from)
        )
        self._running.add(task)
        task.add_done_callback(self._finished)
        return bindings

    def _finished(self, task: asyncio.Task[object]) -> None:
        self._running.discard(task)
        if not task.cancelled() and task.exception() is not None:
            log.error("a started agent's turn failed", exc_info=task.exception())

    async def wait_idle(self) -> None:
        """Waits for every turn started so far (tests)."""
        while self._running:
            await asyncio.gather(*list(self._running), return_exceptions=True)

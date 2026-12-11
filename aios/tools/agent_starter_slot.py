from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.user import User
from aios.tools.agent_starter import AgentStarter
from aios.tools.tool_error import ToolError


class AgentStarterSlot(AgentStarter):
    """Stands in for the `BackgroundAgentStarter` until it is connected at start:
    the tools are built before the gateway, and starting an agent needs it."""

    def __init__(self) -> None:
        self._target: AgentStarter | None = None

    def connect(self, target: AgentStarter) -> None:
        self._target = target

    async def start(
        self, agent: str, user: User, prompt: str, started_from: str
    ) -> list[ChannelBinding]:
        if self._target is None:
            raise ToolError("starting agents is not ready yet")
        return await self._target.start(agent, user, prompt, started_from)

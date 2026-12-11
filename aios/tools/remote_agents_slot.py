from aios.entities.agents.agent import Agent
from aios.entities.users.user import User
from aios.tools.remote_agents import RemoteAgents
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError


class RemoteAgentsSlot(RemoteAgents):
    """Stands in for the runners' `RemoteAgents` until they are connected at
    start: the tools are built before the engine that runs remote agents, and
    that engine needs the tools."""

    def __init__(self) -> None:
        self._target: RemoteAgents | None = None

    def connect(self, target: RemoteAgents) -> None:
        self._target = target

    def available_to(self, user: User) -> list[Agent]:
        return self._target.available_to(user) if self._target else []

    async def run(self, agent: str, task: str, context: ToolContext) -> str:
        if self._target is None:
            raise ToolError("Runners are not ready yet.")
        return await self._target.run(agent, task, context)

from abc import ABC, abstractmethod

from aios.entities.agents.agent import Agent
from aios.entities.users.user import User
from aios.tools.tool_context import ToolContext


class RemoteAgents(ABC):
    """The agents that run on runners, for an agent in ai-os to hand work to."""

    @abstractmethod
    def available_to(self, user: User) -> list[Agent]:
        """The enabled agents with `runs_on` that are available to `user`."""

    @abstractmethod
    async def run(self, agent: str, task: str, context: ToolContext) -> str:
        """Runs `task` with `agent` on a runner, in the turn's conversation and for
        its user, and returns the agent's answer. Raises `ToolError` when it cannot."""

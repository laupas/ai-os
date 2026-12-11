from typing import Any

from aios.agents.agent_catalog import AgentCatalog
from aios.entities.agents.agent import Agent
from aios.entities.users.user import User
from aios.tools.agent_starter import AgentStarter
from aios.tools.aios_tool import AiosTool
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError


class RunAgentTool(AiosTool):
    """Starts another agent in a new conversation of the turn's user, in the
    background, like a trigger firing now. Whether that is allowed and asked is
    decided by `RunAgentApprovalRule` before this runs. It does not wait: the
    agent answers the user in its own conversation."""

    NAME = "run_agent"

    def __init__(self, agents: AgentCatalog, starter: AgentStarter) -> None:
        self._agents = agents
        self._starter = starter

    @staticmethod
    def startable(agents: AgentCatalog, user: User) -> list[Agent]:
        """The agents a turn of `user` may start: never the orchestrator (it is
        what the user talks to anyway) or the configurator."""
        return [a for a in agents.delegates_for(user) if a.id != AgentCatalog.CONFIGURATOR]

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def description(self) -> str:
        return "Start another agent in a new conversation of the user."

    @property
    def input_schema(self) -> dict[str, Any]:
        return self._schema([])

    def description_for(self, context: ToolContext) -> str:
        agents = self.startable(self._agents, context.user)
        if not agents:
            return "Start another agent in a new conversation. None is available."
        lines = [f"- {a.id}: {a.description}" for a in agents]
        return (
            "Start another agent in a new conversation of the user, in the background, "
            "like a trigger firing now. It may need a human's approval, which is asked "
            "automatically. It does not wait: the agent works on its own and answers the "
            "user in its conversation, where the user can reply. Give it everything it "
            "needs in `prompt`; it does not see this conversation. Agents:\n" + "\n".join(lines)
        )

    def input_schema_for(self, context: ToolContext) -> dict[str, Any]:
        return self._schema([a.id for a in self.startable(self._agents, context.user)])

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        agent = str(args.get("agent", ""))
        prompt = str(args.get("prompt", "")).strip()
        if not prompt:
            raise ToolError("Give the agent a prompt.")
        if agent not in {a.id for a in self.startable(self._agents, context.user)}:
            raise ToolError(f"{agent or 'That agent'} cannot be started for {context.user.name}.")
        bindings = await self._starter.start(agent, context.user, prompt, context.conversation_id)
        if not bindings:
            raise ToolError(f"{context.user.name} cannot be reached on any channel.")
        places = ", ".join(sorted({b.channel for b in bindings}))
        return f"Started {agent} in a new conversation ({places}); it goes on by itself."

    @staticmethod
    def _schema(agents: list[str]) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "agent": {"type": "string", "enum": agents or ["none"]},
                "prompt": {"type": "string", "description": "What the agent should do"},
            },
            "required": ["agent", "prompt"],
        }

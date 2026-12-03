from typing import Any

from aios.tools.aios_tool import AiosTool
from aios.tools.remote_agents import RemoteAgents
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError


class RunRemoteAgentTool(AiosTool):
    """Hands a task to an agent that runs on a runner, another computer, and waits
    for its answer. An agent that may delegate may use it (`AgentGrantRule`);
    which agents it reaches is checked there and by the runner placement."""

    NAME = "run_remote_agent"

    def __init__(self, agents: RemoteAgents) -> None:
        self._agents = agents

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def description(self) -> str:
        agents = self._agents.all()
        if not agents:
            return "Hand a task to an agent on a runner. No agent runs on a runner."
        lines = [f"- {a.id}: {a.description}" for a in agents]
        return (
            "Hand a task to an agent that runs on another computer (a runner) and get its "
            "answer. Use this, not Task, for these agents. Give it everything it needs in "
            "`task`; it continues where it left off when this conversation hands it work "
            "again. Agents:\n" + "\n".join(lines)
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "agent": {"type": "string", "enum": [a.id for a in self._agents.all()] or ["none"]},
                "task": {"type": "string", "description": "What the agent should do"},
            },
            "required": ["agent", "task"],
        }

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        agent = str(args.get("agent", ""))
        task = str(args.get("task", "")).strip()
        if not task:
            raise ToolError("Give the agent a task.")
        return await self._agents.run(agent, task, context)

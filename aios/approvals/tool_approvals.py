from collections.abc import Callable

from aios.config.approval_config import ApprovalConfig
from aios.entities.agents.agent import Agent
from aios.entities.agents.tool_approval import ToolApproval
from aios.storage.collection import Collection


class ToolApprovals:
    """Whether a tool call is asked, allowed or denied, as configured: a global
    `deny` first, then the calling agent's own setting, then `approval.tools`.
    None when nothing is configured for the tool.

    A tool's own name is looked up before its connector's `mcp__<connector>__*`.
    """

    def __init__(self, config: Callable[[], ApprovalConfig], agents: Collection[Agent]) -> None:
        self._config = config
        self._agents = agents

    def setting(self, agent: str | None, tool: str) -> ToolApproval | None:
        configured = self._lookup(self._config().tools, tool)
        if configured is ToolApproval.DENY:
            return configured
        spec = self._agents.get(agent) if agent else None
        own = self._lookup(spec.approvals, tool) if spec else None
        return own or configured

    @staticmethod
    def _lookup(settings: dict[str, ToolApproval], tool: str) -> ToolApproval | None:
        if tool in settings:
            return settings[tool]
        if tool.startswith("mcp__"):
            server = tool[5:].partition("__")[0]
            return settings.get(f"mcp__{server}__*")
        return None

from pydantic import BaseModel

from aios.entities.agents.tool_approval import ToolApproval
from aios.entities.runners.host_access import HostAccess
from aios.entities.users.audience_entry import AudienceEntry


class AgentRequest(BaseModel):
    """An agent as the console sends it. `name` is read only when creating one; on a
    change, fields left out keep their value."""

    name: str | None = None
    description: str | None = None
    prompt: str | None = None
    model: str | None = None
    enabled: bool = True
    builtin_tools: list[str] = []
    skills: list[str] = []
    connectors: dict[str, list[str] | None] = {}
    approvals: dict[str, ToolApproval] = {}
    available_to: list[AudienceEntry] | None = None
    """Who may use it; None: administrators only."""
    runs_on: list[str] = []
    host_access: HostAccess = HostAccess.SANDBOX

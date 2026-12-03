from pydantic import BaseModel

from aios.entities.agents.tool_approval import ToolApproval
from aios.entities.runners.host_access import HostAccess
from aios.entities.users.audience_entry import AudienceEntry


class Agent(BaseModel):
    """An agent: what it is for, its prompt, and what it may use. `id` is its name.

    Stored in /data and edited in the console; the repo's `agents/*.md` only seed
    an empty store.
    """

    id: str
    description: str
    prompt: str
    model: str | None = None
    """None inherits the session's model."""
    enabled: bool = True
    builtin_tools: list[str] = []
    skills: list[str] = []
    connectors: dict[str, list[str] | None] = {}
    """Connector name to the tools granted on it; `None` as a value grants all."""
    approvals: dict[str, ToolApproval] = {}
    """Tool name (`mcp__<connector>__*` for all of a connector's) to whether this
    agent's calls are asked first. Overrides `approval.tools`, except its `deny`; a
    tool left out follows `approval.tools`."""
    available_to: list[AudienceEntry] | None = None
    """Who may talk to it or have it work for them: `everyone`, `group:<id>`,
    `role:<id>`, `user:<id>`. None: administrators only. The orchestrator is
    everyone's."""
    runs_on: list[str] = []
    """Labels a runner must all have for this agent to run there; empty: in ai-os
    itself. Set by administrators only."""
    host_access: HostAccess = HostAccess.SANDBOX
    """What it may reach on the runner's computer, at most what the runner allows.
    Means nothing without `runs_on`. Set by administrators only."""

    @property
    def remote(self) -> bool:
        return bool(self.runs_on)

    @property
    def name(self) -> str:
        return self.id

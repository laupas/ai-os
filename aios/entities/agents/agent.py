from typing import Any

from pydantic import BaseModel, field_validator, model_validator

from aios.entities.agents.data_access import DataAccess
from aios.entities.agents.permission_values import PermissionValues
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
    permissions: dict[str, ToolApproval | DataAccess] = {}
    """This agent's own settings over the global `permissions` in aios.yaml, with
    the same keys: a tool (`mcp__<connector>__*` for all of a connector's) to `ask`,
    `allow` or `deny`, and `data:<collection>` to `none`, `read`,
    `ask` or `write`. A key left out follows the global setting; a global `deny` or
    `none` is final. Formerly `approvals`, which is still read."""
    available_to: list[AudienceEntry] | None = None
    """Who may talk to it or have it work for them: `everyone`, `group:<id>`,
    `team:<id>`. None: administrators only. The orchestrator is
    everyone's."""
    runs_on: list[str] = []
    """Labels a runner must all have for this agent to run there; empty: in ai-os
    itself. Set by administrators only."""
    host_access: HostAccess = HostAccess.SANDBOX
    """What it may reach on the runner's computer, at most what the runner allows.
    Means nothing without `runs_on`. Set by administrators only."""
    propose_skills: bool | None = None
    """Whether it may propose skills (`propose_skill`), each approved by an
    administrator. None, the default, means off, like False (`SkillProposalSwitch`)."""

    @model_validator(mode="before")
    @classmethod
    def _approvals_are_permissions(cls, data: Any) -> Any:
        if isinstance(data, dict) and "approvals" in data:
            data = dict(data)
            older = data.pop("approvals") or {}
            data["permissions"] = {**older, **(data.get("permissions") or {})}
        return data

    @field_validator("permissions", mode="before")
    @classmethod
    def _parse_permissions(cls, value: Any) -> dict[str, ToolApproval | DataAccess]:
        return PermissionValues.parse(value)

    @property
    def remote(self) -> bool:
        return bool(self.runs_on)

    @property
    def name(self) -> str:
        return self.id

from aios.agents.agent_catalog import AgentCatalog
from aios.approvals.permission_settings import PermissionSettings
from aios.connectors.connector_catalog import ConnectorCatalog
from aios.entities.agents.agent import Agent
from aios.entities.agents.data_access import DataAccess
from aios.entities.agents.permission_values import DATA_PREFIX, PermissionValues
from aios.entities.agents.tool_approval import ToolApproval
from aios.entities.users.audience_entry import EVERYONE
from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.storage.collection import Collection
from aios.storage.collection_registry import CollectionRegistry
from aios.users.audience import Audience
from aios.web.web_caller import WebCaller


class AgentEditScope:
    """What somebody with `manage_agents` but not `administer` may do to an agent,
    so that the right cannot be turned into more access than they have.

    They leave the fixed agents alone, add no built-in tool (the file tools reach
    the server's files) and no tool of ai-os's own connector, grant only connectors
    that are available to them, and make an agent available only to their own
    groups, their own teams or everyone. They change whether a tool is asked only on
    those connectors, and its `permissions` only to tighten them: a tool to `ask` or
    `deny`, never `allow`; a collection to no more than the global `permissions`
    give every agent. Where an agent runs (`runs_on`, `host_access`) is not theirs
    to change. What an administrator granted before stays as it is: only what a
    save adds is checked. Administrators may do anything."""

    def __init__(
        self,
        agents: AgentCatalog,
        connectors: ConnectorCatalog,
        groups: Collection[Group],
        audience: Audience,
        permissions: PermissionSettings | None = None,
        registry: CollectionRegistry | None = None,
    ) -> None:
        self._agents = agents
        self._connectors = connectors
        self._groups = groups
        self._audience = audience
        self._permissions = permissions
        self._registry = registry

    def connectors(self, caller: WebCaller) -> set[str] | None:
        """The connectors the caller may grant; None: every one, ai-os's own included."""
        if caller.can(Permission.ADMINISTER):
            return None
        return {
            c.id
            for c in self._connectors.all()
            if c.enabled and self._audience.includes(caller.user, c.available_to)
        }

    def groups(self, caller: WebCaller) -> list[Group]:
        """The groups the caller may make an agent available to."""
        groups = sorted(self._groups.all(), key=lambda g: g.name.casefold())
        if caller.can(Permission.ADMINISTER):
            return groups
        return [g for g in groups if g.id in caller.user.group_ids]

    def refusal(self, caller: WebCaller, current: Agent | None, wanted: Agent) -> str | None:
        """Why the caller may not turn `current` (None: a new agent) into `wanted`."""
        if caller.can(Permission.ADMINISTER):
            return None
        if self._agents.is_fixed(wanted.id):
            return f"{wanted.id} is a fixed agent; only an administrator changes it"
        before = current or Agent(id=wanted.id, description="", prompt="")
        if wanted.runs_on != before.runs_on or wanted.host_access != before.host_access:
            return "only an administrator decides where an agent runs"
        added_tools = set(wanted.builtin_tools) - set(before.builtin_tools)
        if added_tools:
            return f"only an administrator grants built-in tools: {', '.join(sorted(added_tools))}"
        reach = self.connectors(caller) or set()
        changed = [
            name
            for name, tools in wanted.connectors.items()
            if before.connectors.get(name, ...) != tools and name not in reach
        ]
        if changed:
            return f"not available to you, so not yours to grant: {', '.join(sorted(changed))}"
        keys = set(wanted.permissions) | set(before.permissions)
        changed_keys = [k for k in keys if wanted.permissions.get(k) != before.permissions.get(k)]
        foreign = [
            key
            for key in changed_keys
            if not PermissionValues.is_data(key)
            and not (key.startswith("mcp__") and key[5:].partition("__")[0] in reach)
        ]
        if foreign:
            return f"not available to you, so not yours to approve: {', '.join(sorted(foreign))}"
        looser = [k for k in changed_keys if self._loosens(k, wanted.permissions.get(k))]
        if looser:
            return f"only an administrator loosens: {', '.join(sorted(looser))}"
        own = {
            EVERYONE,
            *(f"group:{g}" for g in caller.user.group_ids),
            *(f"team:{t}" for t in caller.user.team_ids),
        }
        added = set(wanted.available_to or []) - set(before.available_to or []) - own
        if added:
            return f"available only to your own groups and teams, not: {', '.join(sorted(added))}"
        return None

    def _loosens(self, key: str, value: ToolApproval | DataAccess | None) -> bool:
        """Whether setting `key` to `value` gives more than the global `permissions`."""
        if value is None:
            return False  # back to the global setting
        if isinstance(value, ToolApproval):
            return value is ToolApproval.ALLOW
        collection = self._registry.get(key[len(DATA_PREFIX) :]) if self._registry else None
        if collection is None or self._permissions is None:
            return True
        if not self._permissions.configurable(collection.definition):
            return True
        return value.rank > self._permissions.global_data(collection.definition).rank

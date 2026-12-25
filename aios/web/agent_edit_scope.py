from collections.abc import Callable

from aios.agents.agent_catalog import AgentCatalog
from aios.agents.agent_grant_rule import (
    DATA_TOOLS,
    REMOTE_DELEGATE_TOOL,
    SWITCHED_TOOLS,
    TURN_TOOLS,
)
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
from aios.users.acting_user import ActingUser
from aios.users.audience import Audience


class AgentEditScope:
    """What somebody with `manage_agents` but not `administer` may do to an agent,
    so that the right cannot be turned into more access than they have.

    They leave the fixed agents alone, add only the built-in tools aios.yaml leaves to them
    (`agent.manager_builtin_tools`; the others reach the server's files), and change whether one
    of those is asked only to tighten it, grant only connectors that are available to them and
    ai-os's own tools (`aios_tools`, one by one: every call still goes through the approvals),
    and make an agent available only to their own groups, their own teams or everyone. They
    change whether a tool is asked only on those connectors, and its `permissions` only to
    tighten them: a tool to `ask` or `deny`, never `allow`; a collection to no more than the
    global `permissions` give every agent. Where an agent runs (`runs_on`, `host_access`) is not
    theirs to change. What an administrator granted before stays as it is: only what a save adds
    is checked, except that an agent they widen the audience of must be one they could have made
    themselves (only their built-in tools, connectors and ai-os's own tools), and that removing
    a setting is checked like changing it. They edit any agent available to them that is not
    fixed (`may_edit`), its prompt included, and so a skill only if every agent using it is one:
    what an administrator granted stays with the agent, and only what they add is checked. They
    delete only an agent they could have made themselves (`may_change`), since that removes what
    an administrator set up. Administrators may do anything."""

    def __init__(
        self,
        agents: AgentCatalog,
        connectors: ConnectorCatalog,
        groups: Collection[Group],
        audience: Audience,
        permissions: PermissionSettings | None = None,
        registry: CollectionRegistry | None = None,
        manager_tools: Callable[[], list[str]] | None = None,
    ) -> None:
        self._agents = agents
        self._connectors = connectors
        self._groups = groups
        self._audience = audience
        self._permissions = permissions
        self._registry = registry
        self._manager_tools = manager_tools or (lambda: [])

    def manager_tools(self) -> set[str]:
        """The built-in tools an agent manager may grant (never Bash)."""
        return {t for t in self._manager_tools() if t != "Bash"}

    def connectors(self, caller: ActingUser) -> set[str] | None:
        """The connectors the caller may grant, ai-os's own included (but only its
        `aios_tools`); None: every one, with every tool."""
        if caller.can(Permission.ADMINISTER):
            return None
        return {ConnectorCatalog.BUILTIN} | {
            c.id
            for c in self._connectors.all()
            if c.enabled and self._audience.includes(caller.user, c.available_to)
        }

    def aios_tools(self) -> list[str]:
        """ai-os's own tools an agent is given with a tick: not `run_remote_agent`
        (it goes with delegation), the data tools (with `permissions`), the turn
        tools (every agent has them) or `propose_skill` (its own switch)."""
        return [
            t
            for t in self._connectors.builtin_tools()
            if f"mcp__{ConnectorCatalog.BUILTIN}__{t}" != REMOTE_DELEGATE_TOOL
            and t not in DATA_TOOLS
            and t not in TURN_TOOLS
            and t not in SWITCHED_TOOLS
        ]

    def groups(self, caller: ActingUser) -> list[Group]:
        """The groups the caller may make an agent available to."""
        groups = sorted(self._groups.all(), key=lambda g: g.name.casefold())
        if caller.can(Permission.ADMINISTER):
            return groups
        return [g for g in groups if g.id in caller.user.group_ids]

    def may_edit(self, caller: ActingUser, agent: Agent) -> str | None:
        """Why the caller may not edit `agent` at all; None: they may, and `refusal`
        then checks what the edit adds."""
        if caller.can(Permission.ADMINISTER):
            return None
        if self._agents.is_fixed(agent.id):
            return f"{agent.id} is a fixed agent; only an administrator changes it"
        if not self._audience.includes(caller.user, agent.available_to):
            return f"{agent.id} is not available to you; only an administrator changes it"
        return None

    def may_change(self, caller: ActingUser, agent: Agent) -> str | None:
        """Why the caller may not delete `agent`; None: they may. Only an agent they
        could have made themselves."""
        if caller.can(Permission.ADMINISTER):
            return None
        if not self._audience.includes(caller.user, agent.available_to):
            return f"{agent.id} is not available to you; only an administrator changes it"
        # Validated again: settings set without it are text, not their kind.
        problem = self.refusal(caller, None, Agent.model_validate(agent.model_dump()))
        if problem:
            return f"only an administrator changes {agent.id}: {problem}"
        return None

    def refusal(self, caller: ActingUser, current: Agent | None, wanted: Agent) -> str | None:
        """Why the caller may not turn `current` (None: a new agent) into `wanted`."""
        if caller.can(Permission.ADMINISTER):
            return None
        if self._agents.is_fixed(wanted.id):
            return f"{wanted.id} is a fixed agent; only an administrator changes it"
        before = current or Agent(id=wanted.id, description="", prompt="")
        if wanted.runs_on != before.runs_on or wanted.host_access != before.host_access:
            return "only an administrator decides where an agent runs"
        added_tools = set(wanted.builtin_tools) - set(before.builtin_tools) - self.manager_tools()
        if added_tools:
            return f"only an administrator grants built-in tools: {', '.join(sorted(added_tools))}"
        reach = self.connectors(caller) or set()
        own_tools = self.manager_tools()
        changed = [
            name
            for name, tools in wanted.connectors.items()
            if before.connectors.get(name, ...) != tools and name not in reach
        ]
        if changed:
            return f"not available to you, so not yours to grant: {', '.join(sorted(changed))}"
        aios = self._aios_refusal(
            before.connectors.get(ConnectorCatalog.BUILTIN, []),
            wanted.connectors.get(ConnectorCatalog.BUILTIN, []),
        )
        if aios:
            return aios
        keys = set(wanted.permissions) | set(before.permissions)
        changed_keys = [k for k in keys if wanted.permissions.get(k) != before.permissions.get(k)]
        foreign = [
            key
            for key in changed_keys
            if not PermissionValues.is_data(key)
            and key not in own_tools
            and not (key.startswith("mcp__") and key[5:].partition("__")[0] in reach)
        ]
        if foreign:
            return f"not available to you, so not yours to approve: {', '.join(sorted(foreign))}"
        looser = [
            k
            for k in changed_keys
            if self._loosens(k, wanted.permissions.get(k))
            or self._rank(k, wanted.permissions) < self._rank(k, before.permissions)
        ]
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
        widened = set(wanted.available_to or []) - set(before.available_to or [])
        if widened and current is not None:
            # Opening an agent to more people hands them everything it holds, so it
            # must be an agent the caller could have made: checked as a new one.
            problem = self.refusal(caller, None, wanted)
            if problem:
                return f"only an administrator opens this agent to more people: {problem}"
        return None

    def _aios_refusal(self, before: list[str] | None, wanted: list[str] | None) -> str | None:
        """Why turning ai-os's own grant `before` into `wanted` is not the caller's:
        only tools from `aios_tools`, one by one, never "every tool"."""
        if wanted == before:
            return None
        if wanted is None:
            return "only an administrator grants every ai-os tool at once"
        added = set(wanted) - set(before or [])
        refused = added - set(self.aios_tools())
        if refused:
            return f"only an administrator grants: {', '.join(sorted(refused))}"
        return None

    _TOOL_RANK = {ToolApproval.ALLOW: 0, None: 1, ToolApproval.ASK: 2, ToolApproval.DENY: 3}

    def _rank(self, key: str, own: dict) -> int:
        """How strict `key` is for an agent with these `permissions`, the global ones
        included; higher is stricter (a collection's access counts down)."""
        if PermissionValues.is_data(key):
            collection = self._registry.get(key[len(DATA_PREFIX) :]) if self._registry else None
            if collection is None or self._permissions is None:
                return 0
            configured = self._permissions.global_data(collection.definition)
            if configured is DataAccess.NONE or not self._permissions.configurable(
                collection.definition
            ):
                return 0
            value = self._as(DataAccess, own.get(key))
            return -(value or configured).rank
        configured = self._permissions.global_tool(key) if self._permissions else None
        if configured is ToolApproval.DENY:
            return self._TOOL_RANK[configured]
        mine = self._as(ToolApproval, own.get(key))
        if mine is None and key.startswith("mcp__") and not key.endswith("__*"):
            mine = self._as(ToolApproval, own.get(f"mcp__{key[5:].partition('__')[0]}__*"))
        return self._TOOL_RANK[mine or configured]

    @staticmethod
    def _as[T: (ToolApproval, DataAccess)](kind: type[T], value: object) -> T | None:
        """`value` as a setting of that kind, whether stored as one or as its text."""
        try:
            return kind(value) if value is not None else None
        except ValueError:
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

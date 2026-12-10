from collections.abc import Callable

from aios.entities.agents.agent import Agent
from aios.entities.agents.data_access import DataAccess
from aios.entities.agents.permission_values import PermissionValues
from aios.entities.agents.tool_approval import ToolApproval
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.configurable_collections import ConfigurableCollections

Settings = dict[str, ToolApproval | DataAccess]


class PermissionSettings:
    """What `permissions` say for an agent: the global ones in aios.yaml, then the
    agent's own. A global `deny` (tool) or `none` (collection) is final.

    For a tool: its own name is looked up before its connector's
    `mcp__<connector>__*`; None when nothing is set. For a collection: its
    `data:<name>`; one that aios.yaml does not name is `none`, so the file says all
    there is. A collection that is not configurable keeps its built-in access,
    whatever is set.
    """

    def __init__(
        self,
        config: Callable[[], Settings],
        agents: Collection[Agent],
        collections: ConfigurableCollections,
    ) -> None:
        self._config = config
        self._agents = agents
        self._collections = collections

    def tool(self, agent: str | None, tool: str) -> ToolApproval | None:
        configured = self._tool_in(self._config(), tool)
        if configured is ToolApproval.DENY:
            return configured
        spec = self._agents.get(agent) if agent else None
        own = self._tool_in(spec.permissions, tool) if spec else None
        return own or configured

    def global_tool(self, tool: str) -> ToolApproval | None:
        """What aios.yaml says for `tool`, whichever agent calls it."""
        return self._tool_in(self._config(), tool)

    def configurable(self, definition: CollectionDefinition) -> bool:
        return self._collections.includes(definition.name)

    def global_data(self, definition: CollectionDefinition) -> DataAccess:
        if not self._collections.includes(definition.name):
            return DataAccess(definition.agent_access.value)
        return self._data_in(self._config(), definition.name) or DataAccess.NONE

    def data(self, agent: str | None, definition: CollectionDefinition) -> DataAccess:
        configured = self.global_data(definition)
        if configured is DataAccess.NONE or not self._collections.includes(definition.name):
            return configured
        spec = self._agents.get(agent) if agent else None
        own = self._data_in(spec.permissions, definition.name) if spec else None
        return own or configured

    def ceiling(self, definition: CollectionDefinition) -> DataAccess:
        """The most any agent may get: what the per-call rule
        (`DataAccessApprovalRule`) narrows down to the calling agent's."""
        configured = self.global_data(definition)
        if configured is DataAccess.NONE or not self._collections.includes(definition.name):
            return configured
        return DataAccess.WRITE

    def reaches_data(self, agent: str | None, definitions: list[CollectionDefinition]) -> bool:
        """Whether the agent may read any of these collections: it gets the data tools then."""
        return any(self.data(agent, d).allows_read() for d in definitions)

    @staticmethod
    def _tool_in(settings: Settings, tool: str) -> ToolApproval | None:
        found = settings.get(tool)
        if found is None and tool.startswith("mcp__"):
            server = tool[5:].partition("__")[0]
            found = settings.get(f"mcp__{server}__*")
        return found if isinstance(found, ToolApproval) else None

    @staticmethod
    def _data_in(settings: Settings, collection: str) -> DataAccess | None:
        found = settings.get(PermissionValues.data_key(collection))
        return found if isinstance(found, DataAccess) else None

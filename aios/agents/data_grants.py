from aios.agents.agent_grant_rule import DATA_TOOLS
from aios.connectors.connector_catalog import ConnectorCatalog
from aios.entities.agents.agent import Agent
from aios.entities.agents.data_access import DataAccess
from aios.entities.agents.permission_values import PermissionValues

WRITE_TOOLS = {"data_put", "data_delete"}
ALL_DATA = "data:*"
"""For all collections at once: written by this class on 2026-12-08, read no more."""


class DataGrants:
    """Until 2026-12-08 an agent reached ai-os's data by being granted the data
    tools one by one; now every agent has them, and its `permissions` decide. Turns
    such an agent into one that may do what it could before, by a setting for each
    of `collections`: without data tools `none`, with only the reading ones `read`,
    with a writing one what aios.yaml gives. An agent that already sets a collection
    keeps its settings. A `data:*` (all collections, briefly written so) becomes a
    setting for each collection the agent does not set itself."""

    @staticmethod
    def convert(agent: Agent, collections: list[str]) -> Agent:
        return DataGrants._converted(agent, collections, from_tools=True)

    @staticmethod
    def expand(agent: Agent, collections: list[str]) -> Agent:
        """Only the `data:*` into a setting for each collection."""
        return DataGrants._converted(agent, collections, from_tools=False)

    @staticmethod
    def _converted(agent: Agent, collections: list[str], from_tools: bool) -> Agent:
        builtin = ConnectorCatalog.BUILTIN
        connectors = dict(agent.connectors)
        granted = connectors.get(builtin, [])
        permissions = dict(agent.permissions)
        level = permissions.pop(ALL_DATA, None)
        if from_tools and level is None and granted is not None:
            own = any(PermissionValues.is_data(k) for k in permissions)
            tools = set(granted)
            if own:
                pass
            elif not tools & set(DATA_TOOLS):
                level = DataAccess.NONE
            elif not tools & WRITE_TOOLS:
                level = DataAccess.READ
        if isinstance(level, DataAccess):
            for name in collections:
                permissions.setdefault(PermissionValues.data_key(name), level)
        if granted:
            kept = [t for t in granted if t not in DATA_TOOLS]
            if kept:
                connectors[builtin] = kept
            else:
                connectors.pop(builtin)
        if connectors == agent.connectors and permissions == agent.permissions:
            return agent
        return agent.model_copy(update={"connectors": connectors, "permissions": permissions})

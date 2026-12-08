from typing import Any

from aios.approvals.permission_settings import PermissionSettings
from aios.storage.collection_registry import CollectionRegistry


class DataReach:
    """The collections an agent's `permissions` may set, for the agent editor: what
    the global `permissions` give every agent (`global`), whether only the turn
    user's documents are reached, and who approves a write when one is asked."""

    def __init__(self, registry: CollectionRegistry, permissions: PermissionSettings) -> None:
        self._registry = registry
        self._permissions = permissions

    def rows(self) -> list[dict[str, Any]]:
        rows = []
        for collection in sorted(self._registry.all(), key=lambda c: c.name):
            definition = collection.definition
            if not self._permissions.ceiling(definition).allows_read() and (
                not self._permissions.configurable(definition)
            ):
                continue
            if definition.agent_writes_need_approval:
                approval = "always"
            elif definition.owner_field is not None:
                approval = "shared"
            else:
                approval = "none"
            rows.append(
                {
                    "collection": collection.name,
                    "global": self._permissions.global_data(definition).value,
                    "configurable": self._permissions.configurable(definition),
                    "owned": definition.owner_field is not None,
                    "approval": approval,
                    "approver": definition.write_permission.value,
                }
            )
        return rows

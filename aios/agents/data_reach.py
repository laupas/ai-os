from typing import Any

from aios.storage.collection_registry import CollectionRegistry


class DataReach:
    """What ai-os's data tools reach, for the agent editor: which collections an
    agent with them may read or write, whether only the turn user's documents, and
    who approves a write. The data tools take any collection by name, so ticking
    `data_put` for memories also reaches every other collection agents may write."""

    def __init__(self, registry: CollectionRegistry) -> None:
        self._registry = registry

    def rows(self) -> list[dict[str, Any]]:
        rows = []
        for collection in sorted(self._registry.all(), key=lambda c: c.name):
            definition = collection.definition
            access = definition.agent_access
            if not access.allows_read():
                continue
            writes = access.allows_write()
            if not writes:
                approval = None
            elif definition.agent_writes_need_approval:
                approval = "always"
            elif definition.owner_field is not None:
                approval = "shared"
            else:
                approval = "none"
            rows.append(
                {
                    "collection": collection.name,
                    "write": writes,
                    "owned": definition.owner_field is not None,
                    "approval": approval,
                    "approver": definition.write_permission.value if approval else None,
                }
            )
        return rows

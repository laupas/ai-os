from aios.entities.users.permission import Permission
from aios.storage.collection_registry import CollectionRegistry


class ApproverRights:
    """Which rights answer some kind of approval, so the console can tell who has
    approvals to look at: `approve` for tools and an agent's questions, administer
    for configuration changes, `manage_agents` for a change to an agent they could
    make themselves (`AgentChangeApprover`), and the write right of every collection
    an agent may write, since whoever may write it may approve an agent writing it."""

    def __init__(self, registry: CollectionRegistry) -> None:
        self._registry = registry

    def permissions(self) -> frozenset[Permission]:
        written = {
            c.definition.write_permission
            for c in self._registry.all()
            if c.definition.agent_access.allows_write()
        }
        return frozenset(
            {Permission.APPROVE, Permission.ADMINISTER, Permission.MANAGE_AGENTS, *written}
        )

    def any_held(self, held: set[Permission]) -> bool:
        return not self.permissions().isdisjoint(held)

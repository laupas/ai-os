from aios.entities.users.permission import Permission
from aios.storage.collection_registry import CollectionRegistry


class ApproverRights:
    """Which rights answer some kind of approval, so the console can tell who has
    approvals to look at: `approve_own` and `approve_team` (and their family
    `approve`) for tools and an agent's questions, administer for everything, the
    rights that make a change for a change they could make themselves
    (`ApproverCheck`s), and the write right of every collection an agent may write,
    since whoever may write it may approve an agent writing it."""

    def __init__(self, registry: CollectionRegistry) -> None:
        self._registry = registry

    def permissions(self) -> frozenset[Permission]:
        written = {
            c.definition.write_permission
            for c in self._registry.all()
            if c.definition.agent_access.allows_write()
        }
        return frozenset(
            {
                Permission.APPROVE,
                Permission.APPROVE_OWN,
                Permission.APPROVE_TEAM,
                Permission.ADMINISTER,
                Permission.MANAGE_AGENTS,
                Permission.MANAGE_SKILLS,
                Permission.MANAGE_CONNECTORS,
                Permission.MANAGE_TRIGGERS,
                *written,
            }
        )

    def any_held(self, held: set[Permission]) -> bool:
        return not self.permissions().isdisjoint(held)

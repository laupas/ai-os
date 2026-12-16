from aios.entities.memories.consolidation_change import ConsolidationChange
from aios.entities.memories.memory import Memory
from aios.entities.memories.memory_version import MemoryVersion
from aios.entities.users.user import User
from aios.storage.collection import Collection


class ConsolidationPreview:
    """What a change touches, for the console to show before and after: each memory
    in `memory_ids`, in order (for a merge the one kept first, then those folded in).

    While a change waits, that is each memory as it is now; once it was applied, the
    version kept from just before (`MemoryVersion`), since the memory itself is then
    the result or gone. Shown is what `viewer`'s own turns see, and a shared memory to
    whoever may decide the change (an administrator deciding about a team they are
    not in decides about exactly this text); never somebody else's own memory. One
    hidden from them comes back as its id alone, so they see that the change touches
    more than they can read."""

    def __init__(self, memories: Collection[Memory], versions: Collection[MemoryVersion]) -> None:
        self._memories = memories
        self._versions = versions

    def touched(self, viewer: User, change: ConsolidationChange, decides: bool) -> list[dict]:
        before = {
            v.memory.id: v.memory
            for v in (self._versions.get(i) for i in change.version_ids)
            if v is not None
        }
        return [
            self._shown(viewer, i, before.get(i) or self._memories.get(i), decides)
            for i in change.memory_ids
        ]

    @staticmethod
    def _shown(viewer: User, memory_id: str, memory: Memory | None, decides: bool) -> dict:
        if memory is None:
            return {"id": memory_id, "found": False, "visible": False}
        shared = memory.user_id is None
        if not (memory.visible_to(viewer) or (decides and shared)):
            return {"id": memory_id, "found": True, "visible": False}
        return {
            "id": memory_id,
            "found": True,
            "visible": True,
            "kind": memory.kind.value,
            "subject": memory.subject,
            "text": memory.text,
            "user_id": memory.user_id,
            "team_id": memory.team_id,
        }

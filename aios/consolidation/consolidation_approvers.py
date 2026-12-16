from aios.entities.memories.consolidation_change import ConsolidationChange
from aios.entities.memories.consolidation_pass import ConsolidationPass
from aios.entities.memories.consolidation_scope import ConsolidationScope
from aios.entities.memories.memory import Memory
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.users.authorizer import Authorizer


class ConsolidationApprovers:
    """Who may decide a change a consolidation pass proposed, and undo one applied,
    by the rules of an agent's own write to a memory:

    - a change to the pass user's own memories: that user, and nobody else (not even
      an administrator: it is their memory, and they confirm what is kept of them);
    - a change touching a team's or everyone's memory: whoever holds
      `manage_shared_memories` (administrators do), the approver of an agent's write
      to a shared memory, as long as they see every memory it touches and, for an
      addition to a team, are in that team or administer."""

    def __init__(self, authorizer: Authorizer, memories: Collection[Memory]) -> None:
        self._authorizer = authorizer
        self._memories = memories

    def may_decide(self, user: User, run: ConsolidationPass, change: ConsolidationChange) -> bool:
        if change.scope is ConsolidationScope.OWN:
            return user.id == run.user_id
        if not self._authorizer.has(user, Permission.MANAGE_SHARED_MEMORIES):
            return False
        if self._authorizer.has(user, Permission.ADMINISTER):
            return True
        if change.team_id is not None and change.team_id not in user.team_ids:
            return False
        for memory_id in change.memory_ids:
            memory = self._memories.get(memory_id)
            if memory is not None and not memory.visible_to(user):
                return False
        return True

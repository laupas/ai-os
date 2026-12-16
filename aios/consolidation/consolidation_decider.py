from datetime import datetime

from aios.common.id_generator import IdGenerator
from aios.common.secret_scanner import SecretScanner
from aios.consolidation.consolidation_plan import ConsolidationPlan
from aios.consolidation.proposed_memory import ProposedMemory
from aios.consolidation.proposed_merge import ProposedMerge
from aios.consolidation.proposed_removal import ProposedRemoval
from aios.entities.memories.consolidation_action import ConsolidationAction
from aios.entities.memories.consolidation_change import ConsolidationChange
from aios.entities.memories.consolidation_scope import ConsolidationScope
from aios.entities.memories.consolidation_status import ConsolidationStatus
from aios.entities.memories.memory import Memory
from aios.entities.users.user import User

CREDENTIAL = "dropped: looked like a credential"


class ConsolidationDecider:
    """Turns the agent's plan into changes, each with who decides it, by the rules an
    agent's own write to a memory follows (`DataAccessApprovalRule`):

    - the user's own memories: applied at once if they opted in
      (`User.memory_auto_apply`), otherwise waiting for them to confirm;
    - a memory shared with a team or everyone, or a change touching one: always
      waiting, for someone with `manage_shared_memories` (`ConsolidationApprovers`).

    Dropped, never applied, and kept without its text: a change holding something
    that looks like a credential, one touching a memory that already holds one (its
    text reached the agent redacted, so a merge would lose it), one naming a memory
    the user's turns do not see, a team the user is not in, or repeating a memory
    that exists."""

    def __init__(self, scanner: SecretScanner, ids: IdGenerator) -> None:
        self._scanner = scanner
        self._ids = ids

    def decide(
        self, user: User, plan: ConsolidationPlan, memories: dict[str, Memory]
    ) -> list[ConsolidationChange]:
        changes = [self._add(user, p, memories) for p in plan.add]
        changes += [self._merge(user, p, memories) for p in plan.merge]
        changes += [self._remove(user, p, memories) for p in plan.remove]
        return changes

    @staticmethod
    def stamp(memory: Memory) -> datetime:
        """A memory's last change, which a later change to it moves."""
        return memory.updated_at or memory.created_at

    @staticmethod
    def scope_of(memory: Memory) -> ConsolidationScope:
        if memory.user_id is not None:
            return ConsolidationScope.OWN
        return ConsolidationScope.TEAM if memory.team_id else ConsolidationScope.EVERYONE

    def _add(
        self, user: User, proposal: ProposedMemory, memories: dict[str, Memory]
    ) -> ConsolidationChange:
        scope, team_id = self._scope(proposal.scope)
        change = ConsolidationChange(
            id=self._ids.new_id(),
            action=ConsolidationAction.ADD,
            scope=scope or ConsolidationScope.OWN,
            team_id=team_id,
            kind=proposal.kind,
            subject=proposal.subject,
            text=proposal.text,
            reason=self._clean(proposal.reason),
            status=ConsolidationStatus.PENDING,
        )
        if self._holds_secret(proposal.subject, proposal.text):
            return self._dropped(change, CREDENTIAL)
        if scope is None or (team_id is not None and team_id not in user.team_ids):
            return self._dropped(change, "dropped: not a scope of this user")
        if any(self._same(m, proposal) for m in memories.values()):
            return self._dropped(change, "dropped: already remembered")
        return self._routed(user, change)

    def _merge(
        self, user: User, proposal: ProposedMerge, memories: dict[str, Memory]
    ) -> ConsolidationChange:
        ids = list(dict.fromkeys(proposal.ids))
        found = [memories[i] for i in ids if i in memories]
        kept = found[0] if found else None
        change = ConsolidationChange(
            id=self._ids.new_id(),
            action=ConsolidationAction.MERGE,
            scope=self._widest(found),
            team_id=kept.team_id if kept else None,
            kind=proposal.kind or (kept.kind if kept else None),
            subject=proposal.subject
            if proposal.subject is not None
            else (kept.subject if kept else None),
            text=proposal.text,
            memory_ids=ids,
            seen={m.id: self.stamp(m) for m in found},
            reason=self._clean(proposal.reason),
            status=ConsolidationStatus.PENDING,
        )
        if self._holds_secret(proposal.subject, proposal.text):
            return self._dropped(change, CREDENTIAL)
        if len(found) != len(ids):
            return self._dropped(change, "dropped: names a memory this user cannot see")
        if any(self._scanner.find(m.text) for m in found):
            return self._dropped(change, "dropped: a memory it touches holds a credential")
        if len(found) == 1 and kept is not None and kept.text.strip() == proposal.text.strip():
            return self._dropped(change, "dropped: nothing changes")
        return self._routed(user, change)

    def _remove(
        self, user: User, proposal: ProposedRemoval, memories: dict[str, Memory]
    ) -> ConsolidationChange:
        memory = memories.get(proposal.id)
        change = ConsolidationChange(
            id=self._ids.new_id(),
            action=ConsolidationAction.REMOVE,
            scope=self.scope_of(memory) if memory else ConsolidationScope.OWN,
            team_id=memory.team_id if memory else None,
            kind=memory.kind if memory else None,
            subject=memory.subject if memory else None,
            memory_ids=[proposal.id],
            seen={memory.id: self.stamp(memory)} if memory else {},
            reason=self._clean(proposal.reason),
            status=ConsolidationStatus.PENDING,
        )
        if memory is None:
            return self._dropped(change, "dropped: names a memory this user cannot see")
        return self._routed(user, change)

    def _routed(self, user: User, change: ConsolidationChange) -> ConsolidationChange:
        if change.scope is ConsolidationScope.OWN and user.memory_auto_apply:
            return change.model_copy(update={"status": ConsolidationStatus.APPLIED})
        return change

    def _dropped(self, change: ConsolidationChange, reason: str) -> ConsolidationChange:
        return change.model_copy(
            update={
                "status": ConsolidationStatus.DROPPED,
                "reason": reason,
                "text": None,
                "subject": None if reason == CREDENTIAL else change.subject,
            }
        )

    def _clean(self, reason: str | None) -> str | None:
        """The agent's reason, unless it holds a credential: then none is kept."""
        return None if self._holds_secret(reason) else reason

    def _holds_secret(self, *texts: str | None) -> bool:
        return any(self._scanner.find(text) for text in texts if text)

    @staticmethod
    def _scope(scope: str) -> tuple[ConsolidationScope | None, str | None]:
        value = scope.strip()
        if value in ("own", ""):
            return ConsolidationScope.OWN, None
        if value == "everyone":
            return ConsolidationScope.EVERYONE, None
        if value.startswith("team:") and value[5:].strip():
            return ConsolidationScope.TEAM, value[5:].strip()
        return None, None

    def _widest(self, memories: list[Memory]) -> ConsolidationScope:
        scopes = {self.scope_of(m) for m in memories}
        for scope in (ConsolidationScope.EVERYONE, ConsolidationScope.TEAM):
            if scope in scopes:
                return scope
        return ConsolidationScope.OWN

    @staticmethod
    def _same(memory: Memory, proposal: ProposedMemory) -> bool:
        return (
            memory.kind == proposal.kind
            and (memory.subject or "").casefold().strip()
            == (proposal.subject or "").casefold().strip()
            and memory.text.casefold().strip() == proposal.text.casefold().strip()
        )

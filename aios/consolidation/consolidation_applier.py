import asyncio

from aios.audit.audit_trail import AuditTrail
from aios.common.clock import Clock
from aios.common.id_generator import IdGenerator
from aios.consolidation.consolidation_decider import ConsolidationDecider
from aios.consolidation.consolidation_refused import ConsolidationRefused
from aios.entities.audit.audit_action import AuditAction
from aios.entities.memories.consolidation_action import ConsolidationAction
from aios.entities.memories.consolidation_change import ConsolidationChange
from aios.entities.memories.consolidation_pass import ConsolidationPass
from aios.entities.memories.consolidation_scope import ConsolidationScope
from aios.entities.memories.consolidation_status import ConsolidationStatus
from aios.entities.memories.memory import Memory
from aios.entities.memories.memory_source import MemorySource
from aios.entities.memories.memory_version import MemoryVersion
from aios.entities.users.user import User
from aios.storage.collection import Collection

AREA = "memories"
CHANNEL = "consolidation"


class ConsolidationApplier:
    """The only way a consolidation pass's changes reach the memories, from the pass
    itself or from a decision in the console:

    - before a memory is changed or removed, it is kept as a `MemoryVersion`, so
      the change can be undone for `keep_days`;
    - a change is applied only if every memory it touches is as the pass read it;
      otherwise it is outdated and nothing is written;
    - every write is in the audit trail (field names, never the text: memories are
      personal), and the change's record in the pass says who decided and when.

    Who may decide is `ConsolidationApprovers`' question, asked by the caller."""

    def __init__(
        self,
        memories: Collection[Memory],
        versions: Collection[MemoryVersion],
        passes: Collection[ConsolidationPass],
        trail: AuditTrail,
        clock: Clock,
        ids: IdGenerator,
    ) -> None:
        self._memories = memories
        self._versions = versions
        self._passes = passes
        self._trail = trail
        self._clock = clock
        self._ids = ids
        self._lock = asyncio.Lock()

    async def apply(
        self, run: ConsolidationPass, change: ConsolidationChange, by: User | None = None
    ) -> ConsolidationChange:
        """Applies a change the pass routed as applied, or accepts a pending one (`by`
        is who said yes). An outdated change is recorded as such, not raised."""
        async with self._lock:
            run = self._current(run)
            change = run.change(change.id) or change
            if by is not None and change.status is not ConsolidationStatus.PENDING:
                raise ConsolidationRefused(f"this change is {change.status.value} already")
            if self._outdated(change):
                done = self._decided(change, ConsolidationStatus.OUTDATED, by)
            else:
                done = await self._write(run, change, by)
            await self._save(run, done)
            return done

    async def reject(
        self, run: ConsolidationPass, change: ConsolidationChange, by: User
    ) -> ConsolidationChange:
        async with self._lock:
            run = self._current(run)
            change = run.change(change.id) or change
            if change.status is not ConsolidationStatus.PENDING:
                raise ConsolidationRefused(f"this change is {change.status.value} already")
            done = self._decided(change, ConsolidationStatus.REJECTED, by)
            await self._save(run, done)
            return done

    async def undo(
        self, run: ConsolidationPass, change: ConsolidationChange, by: User
    ) -> ConsolidationChange:
        """Puts back what an applied change replaced, from its kept versions, and takes
        away what it added; refused when those memories changed since."""
        async with self._lock:
            run = self._current(run)
            change = run.change(change.id) or change
            if not change.status.applied:
                raise ConsolidationRefused(f"this change is {change.status.value}, not applied")
            versions = [self._versions.get(v) for v in change.version_ids]
            if any(v is None for v in versions):
                raise ConsolidationRefused("its previous version is no longer kept")
            if change.action is ConsolidationAction.ADD:
                await self._undo_add(change)
            else:
                await self._undo_replace(change, [v for v in versions if v is not None])
            done = self._decided(change, ConsolidationStatus.UNDONE, by)
            await self._save(run, done)
            return done

    async def _write(
        self, run: ConsolidationPass, change: ConsolidationChange, by: User | None
    ) -> ConsolidationChange:
        status = ConsolidationStatus.APPLIED if by is None else ConsolidationStatus.ACCEPTED
        now = self._clock.now()
        source = MemorySource(channel=CHANNEL, user_id=by.id if by else run.user_id)
        detail = f"memory consolidation {run.id}"
        if change.action is ConsolidationAction.ADD:
            memory = Memory(
                id=self._ids.new_id(),
                user_id=run.user_id if change.scope is ConsolidationScope.OWN else None,
                team_id=change.team_id if change.scope is ConsolidationScope.TEAM else None,
                kind=change.kind,
                subject=change.subject,
                text=change.text or "",
                created_at=now,
                source=source,
            )
            await self._memories.put(memory)
            await self._trail.record(AREA, memory.id, AuditAction.CREATED, detail=detail)
            return self._decided(change, status, by, created_id=memory.id, applied_at=now)
        version_ids = [await self._keep(run, change, i) for i in change.memory_ids]
        if change.action is ConsolidationAction.MERGE:
            first, *rest = change.memory_ids
            kept = self._memories.get(first)
            assert kept is not None
            update = {"text": change.text or kept.text, "updated_at": now, "source": source}
            if change.kind is not None:
                update["kind"] = change.kind
            if change.subject is not None:
                update["subject"] = change.subject
            await self._memories.put(kept.model_copy(update=update))
            fields = sorted(k for k in update if k not in ("updated_at", "source"))
            await self._trail.record(AREA, first, AuditAction.CHANGED, fields, detail=detail)
        else:
            rest = change.memory_ids
        for memory_id in rest:
            await self._memories.delete(memory_id)
            await self._trail.record(AREA, memory_id, AuditAction.DELETED, detail=detail)
        return self._decided(change, status, by, version_ids=version_ids, applied_at=now)

    async def _keep(
        self, run: ConsolidationPass, change: ConsolidationChange, memory_id: str
    ) -> str:
        memory = self._memories.get(memory_id)
        assert memory is not None
        version = MemoryVersion(
            id=self._ids.new_id(),
            memory=memory,
            pass_id=run.id,
            change_id=change.id,
            saved_at=self._clock.now(),
        )
        await self._versions.put(version)
        return version.id

    async def _undo_add(self, change: ConsolidationChange) -> None:
        memory = self._memories.get(change.created_id or "")
        if memory is None:
            return  # deleted since: nothing to take away
        if memory.updated_at is not None and memory.updated_at != change.applied_at:
            raise ConsolidationRefused("the memory it added was changed since; edit it instead")
        await self._memories.delete(memory.id)
        await self._trail.record(
            AREA, memory.id, AuditAction.DELETED, detail="memory consolidation undone"
        )

    async def _undo_replace(
        self, change: ConsolidationChange, versions: list[MemoryVersion]
    ) -> None:
        if change.action is ConsolidationAction.MERGE:
            kept = self._memories.get(change.memory_ids[0])
            if kept is not None and kept.updated_at != change.applied_at:
                raise ConsolidationRefused("the merged memory was changed since; edit it instead")
        for version in versions:
            if self._memories.get(version.memory.id) is None:
                action = AuditAction.CREATED
            else:
                action = AuditAction.CHANGED
            await self._memories.put(version.memory)
            await self._trail.record(
                AREA, version.memory.id, action, detail="memory consolidation undone"
            )

    def _outdated(self, change: ConsolidationChange) -> bool:
        for memory_id, seen in change.seen.items():
            memory = self._memories.get(memory_id)
            if memory is None or ConsolidationDecider.stamp(memory) != seen:
                return True
        return False

    def _decided(
        self,
        change: ConsolidationChange,
        status: ConsolidationStatus,
        by: User | None,
        **extra: object,
    ) -> ConsolidationChange:
        update: dict[str, object] = {"status": status, **extra}
        if by is not None:
            update |= {"decided_by": by.id, "decided_at": self._clock.now()}
        return change.model_copy(update=update)

    def _current(self, run: ConsolidationPass) -> ConsolidationPass:
        return self._passes.get(run.id) or run

    async def _save(self, run: ConsolidationPass, change: ConsolidationChange) -> None:
        await self._passes.put(self._current(run).with_change(change))

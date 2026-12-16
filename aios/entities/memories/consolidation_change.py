from datetime import datetime

from pydantic import BaseModel

from aios.entities.memories.consolidation_action import ConsolidationAction
from aios.entities.memories.consolidation_scope import ConsolidationScope
from aios.entities.memories.consolidation_status import ConsolidationStatus
from aios.entities.memories.memory_kind import MemoryKind


class ConsolidationChange(BaseModel):
    """One change a memory consolidation pass proposed, and what became of it."""

    id: str
    action: ConsolidationAction
    scope: ConsolidationScope
    """The widest scope among what it touches (`OWN` only if all are the user's)."""
    team_id: str | None = None
    """For an addition shared with a team: which one."""
    kind: MemoryKind | None = None
    subject: str | None = None
    text: str | None = None
    """The memory's text after the change; None for a removal or a dropped change."""
    memory_ids: list[str] = []
    """The memories it touches: for a merge the one kept first, then those folded in."""
    seen: dict[str, datetime] = {}
    """Each touched memory's last change when the pass read it; a later change makes
    the proposal outdated."""
    reason: str | None = None
    """Why the agent proposed it, or why it was dropped."""
    status: ConsolidationStatus
    applied_at: datetime | None = None
    """When it was written; undoing it is refused once a memory it wrote changed later."""
    created_id: str | None = None
    """The memory an applied addition made."""
    version_ids: list[str] = []
    """The kept versions (`MemoryVersion`) of what an applied change replaced."""
    decided_by: str | None = None
    """The user who accepted, rejected or undid it; None for the pass itself."""
    decided_at: datetime | None = None

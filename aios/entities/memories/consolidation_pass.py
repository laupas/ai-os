from datetime import datetime

from pydantic import BaseModel

from aios.entities.memories.consolidation_change import ConsolidationChange
from aios.entities.memories.consolidation_outcome import ConsolidationOutcome
from aios.entities.usage.token_counts import TokenCounts


class ConsolidationPass(BaseModel):
    """One user's memory consolidation pass, kept in the data dir: what it read, what
    it proposed, and what became of each change. Deleted after
    `memory_consolidation.keep_days`, except each user's latest, which says where
    the next pass starts reading."""

    id: str
    user_id: str
    started_at: datetime
    finished_at: datetime | None = None
    outcome: ConsolidationOutcome | None = None
    """None while it runs, or when ai-os stopped before it ended."""
    conversations: int = 0
    """How many conversations it read from."""
    messages: int = 0
    input_chars: int = 0
    truncated: bool = False
    """More was new than fit; the rest is read on the next pass."""
    read_until: datetime | None = None
    """The newest message it read; the next pass reads what came after."""
    error: str | None = None
    tokens: TokenCounts = TokenCounts()
    cost_usd: float = 0.0
    changes: list[ConsolidationChange] = []

    def change(self, change_id: str) -> ConsolidationChange | None:
        return next((c for c in self.changes if c.id == change_id), None)

    def with_change(self, change: ConsolidationChange) -> "ConsolidationPass":
        changes = [change if c.id == change.id else c for c in self.changes]
        return self.model_copy(update={"changes": changes})

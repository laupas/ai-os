from pydantic import BaseModel, ConfigDict

from aios.consolidation.proposed_memory import ProposedMemory
from aios.consolidation.proposed_merge import ProposedMerge
from aios.consolidation.proposed_removal import ProposedRemoval


class ConsolidationPlan(BaseModel):
    """What the `memory` agent proposes in a consolidation pass, as it answered."""

    model_config = ConfigDict(extra="ignore")

    add: list[ProposedMemory] = []
    merge: list[ProposedMerge] = []
    remove: list[ProposedRemoval] = []

    @property
    def size(self) -> int:
        return len(self.add) + len(self.merge) + len(self.remove)

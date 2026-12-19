from aios.entities.goals.goal import Goal
from aios.renames.rename_kind import RenameKind
from aios.renames.rename_part import RenamePart
from aios.storage.collection import Collection


class GoalReferences(RenamePart):
    """A goal names the agent responsible for it, whose follow-ups go to it."""

    def __init__(self, goals: Collection[Goal]) -> None:
        self._goals = goals

    def _using(self, kind: RenameKind, old: str) -> list[Goal]:
        if kind is not RenameKind.AGENT:
            return []
        return [g for g in self._goals.all() if g.agent == old]

    def uses(self, kind: RenameKind, old: str) -> list[str]:
        count = len(self._using(kind, old))
        return [f"{count} goal{'s' if count > 1 else ''}"] if count else []

    async def apply(self, kind: RenameKind, old: str, new: str) -> None:
        for goal in self._using(kind, old):
            await self._goals.put(goal.model_copy(update={"agent": new}))

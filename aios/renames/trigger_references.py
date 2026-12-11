from aios.entities.triggers.trigger import Trigger
from aios.renames.rename_kind import RenameKind
from aios.renames.rename_part import RenamePart
from aios.storage.collection import Collection

FIELD = {RenameKind.AGENT: "agent", RenameKind.WORKFLOW: "workflow"}


class TriggerReferences(RenamePart):
    """A trigger names the agent it goes to, or the workflow it starts."""

    def __init__(self, triggers: Collection[Trigger]) -> None:
        self._triggers = triggers

    def _using(self, kind: RenameKind, old: str) -> list[Trigger]:
        field = FIELD.get(kind)
        return [t for t in self._triggers.all() if field and getattr(t, field) == old]

    def uses(self, kind: RenameKind, old: str) -> list[str]:
        return [f"trigger {t.name}" for t in self._using(kind, old)]

    async def apply(self, kind: RenameKind, old: str, new: str) -> None:
        for trigger in self._using(kind, old):
            await self._triggers.put(trigger.model_copy(update={FIELD[kind]: new}))

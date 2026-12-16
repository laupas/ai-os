from aios.entities.conversations.conversation import Conversation
from aios.renames.rename_kind import RenameKind
from aios.renames.rename_part import RenamePart
from aios.storage.collection import Collection

FIELD = {RenameKind.AGENT: "agent", RenameKind.TRIGGER: "trigger_id"}


class ConversationReferences(RenamePart):
    """A conversation started with an agent stays with it, by name; one a trigger's
    run started stays that trigger's."""

    def __init__(self, conversations: Collection[Conversation]) -> None:
        self._conversations = conversations

    def _using(self, kind: RenameKind, old: str) -> list[Conversation]:
        field = FIELD.get(kind)
        if field is None:
            return []
        return [c for c in self._conversations.all() if getattr(c, field) == old]

    def uses(self, kind: RenameKind, old: str) -> list[str]:
        count = len(self._using(kind, old))
        return [f"{count} conversation{'s' if count > 1 else ''}"] if count else []

    async def apply(self, kind: RenameKind, old: str, new: str) -> None:
        for conversation in self._using(kind, old):
            await self._conversations.put(conversation.model_copy(update={FIELD[kind]: new}))

from aios.entities.conversations.conversation import Conversation
from aios.renames.rename_kind import RenameKind
from aios.renames.rename_part import RenamePart
from aios.storage.collection import Collection


class ConversationReferences(RenamePart):
    """A conversation started with an agent stays with it, by name."""

    def __init__(self, conversations: Collection[Conversation]) -> None:
        self._conversations = conversations

    def _using(self, kind: RenameKind, old: str) -> list[Conversation]:
        if kind is not RenameKind.AGENT:
            return []
        return [c for c in self._conversations.all() if c.agent == old]

    def uses(self, kind: RenameKind, old: str) -> list[str]:
        count = len(self._using(kind, old))
        return [f"{count} conversation{'s' if count > 1 else ''}"] if count else []

    async def apply(self, kind: RenameKind, old: str, new: str) -> None:
        for conversation in self._using(kind, old):
            await self._conversations.put(conversation.model_copy(update={"agent": new}))

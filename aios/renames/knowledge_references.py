from aios.entities.knowledge.knowledge_collection import KnowledgeCollection
from aios.knowledge.knowledge_data_remover import KnowledgeDataRemover
from aios.renames.rename_kind import RenameKind
from aios.renames.rename_part import RenamePart
from aios.storage.collection import Collection


class KnowledgeReferences(RenamePart):
    """A knowledge collection names the agents granted it; a renamed collection
    takes its data folder (index, uploads, status) along."""

    def __init__(
        self, collections: Collection[KnowledgeCollection], data: KnowledgeDataRemover
    ) -> None:
        self._collections = collections
        self._data = data

    def uses(self, kind: RenameKind, old: str) -> list[str]:
        if kind is not RenameKind.AGENT:
            return []
        return [f"knowledge collection {c.id}" for c in self._collections.all() if old in c.agents]

    async def apply(self, kind: RenameKind, old: str, new: str) -> None:
        if kind is RenameKind.KNOWLEDGE:
            self._data.move(old, new)
            return
        if kind is not RenameKind.AGENT:
            return
        for collection in self._collections.all():
            if old in collection.agents:
                agents = [new if a == old else a for a in collection.agents]
                await self._collections.put(collection.model_copy(update={"agents": agents}))

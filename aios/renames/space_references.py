from aios.entities.knowledge.knowledge_collection import KnowledgeCollection
from aios.entities.knowledge.space_source import SpaceSource
from aios.entities.spaces.space import Space
from aios.renames.rename_kind import RenameKind
from aios.renames.rename_part import RenamePart
from aios.spaces.space_data_remover import SpaceDataRemover
from aios.storage.collection import Collection


class SpaceReferences(RenamePart):
    """A space names the agents granted it, and knowledge collections name the
    spaces they read; a renamed space takes its files along."""

    def __init__(
        self,
        spaces: Collection[Space],
        collections: Collection[KnowledgeCollection],
        data: SpaceDataRemover,
    ) -> None:
        self._spaces = spaces
        self._collections = collections
        self._data = data

    def uses(self, kind: RenameKind, old: str) -> list[str]:
        if kind is RenameKind.AGENT:
            return [f"space {s.id}" for s in self._spaces.all() if old in s.agents]
        if kind is RenameKind.SPACE:
            return [f"knowledge collection {c.id}" for c in self._reading(old)]
        return []

    async def apply(self, kind: RenameKind, old: str, new: str) -> None:
        if kind is RenameKind.SPACE:
            self._data.move(old, new)
            for collection in self._reading(old):
                sources = [
                    s.model_copy(update={"space": new})
                    if isinstance(s, SpaceSource) and s.space == old
                    else s
                    for s in collection.sources
                ]
                await self._collections.put(collection.model_copy(update={"sources": sources}))
        elif kind is RenameKind.AGENT:
            for space in self._spaces.all():
                if old in space.agents:
                    agents = {new if a == old else a: v for a, v in space.agents.items()}
                    await self._spaces.put(space.model_copy(update={"agents": agents}))

    def _reading(self, space: str) -> list[KnowledgeCollection]:
        return [c for c in self._collections.all() if space in c.spaces()]

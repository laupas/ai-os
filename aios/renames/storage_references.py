from aios.entities.knowledge.knowledge_collection import KnowledgeCollection
from aios.entities.knowledge.storage_source import StorageSource
from aios.entities.storages.storage import Storage
from aios.entities.triggers.trigger import Trigger
from aios.renames.rename_kind import RenameKind
from aios.renames.rename_part import RenamePart
from aios.storage.collection import Collection
from aios.storages.storage_data_remover import StorageDataRemover


class StorageReferences(RenamePart):
    """A storage names the agents granted it and the connector it syncs with;
    knowledge collections name the storages they read, and triggers the storage they
    sync. A renamed storage takes its files along."""

    def __init__(
        self,
        storages: Collection[Storage],
        collections: Collection[KnowledgeCollection],
        data: StorageDataRemover,
        triggers: Collection[Trigger] | None = None,
    ) -> None:
        self._triggers = triggers
        self._storages = storages
        self._collections = collections
        self._data = data

    def uses(self, kind: RenameKind, old: str) -> list[str]:
        if kind is RenameKind.AGENT:
            return [f"storage {s.id}" for s in self._storages.all() if old in s.agents]
        if kind is RenameKind.STORAGE:
            return [f"knowledge collection {c.id}" for c in self._reading(old)] + [
                f"trigger {t.id}" for t in self._syncing(old)
            ]
        if kind is RenameKind.CONNECTOR:
            return [
                f"storage {s.id}"
                for s in self._storages.all()
                if s.sync and s.sync.connector == old
            ]
        return []

    async def apply(self, kind: RenameKind, old: str, new: str) -> None:
        if kind is RenameKind.STORAGE:
            self._data.move(old, new)
            for collection in self._reading(old):
                sources = [
                    s.model_copy(update={"storage": new})
                    if isinstance(s, StorageSource) and s.storage == old
                    else s
                    for s in collection.sources
                ]
                await self._collections.put(collection.model_copy(update={"sources": sources}))
            for trigger in self._syncing(old):
                await self._triggers.put(trigger.model_copy(update={"sync": new}))  # type: ignore[union-attr]
        elif kind is RenameKind.CONNECTOR:
            for storage in self._storages.all():
                if storage.sync is not None and storage.sync.connector == old:
                    sync = storage.sync.model_copy(update={"connector": new})
                    await self._storages.put(storage.model_copy(update={"sync": sync}))
        elif kind is RenameKind.AGENT:
            for storage in self._storages.all():
                if old in storage.agents:
                    agents = {new if a == old else a: v for a, v in storage.agents.items()}
                    await self._storages.put(storage.model_copy(update={"agents": agents}))

    def _syncing(self, storage: str) -> list[Trigger]:
        if self._triggers is None:
            return []
        return [t for t in self._triggers.all() if t.sync == storage]

    def _reading(self, storage: str) -> list[KnowledgeCollection]:
        return [c for c in self._collections.all() if storage in c.storages()]

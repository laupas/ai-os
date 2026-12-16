from aios.entities.knowledge.knowledge_collection import KnowledgeCollection
from aios.entities.knowledge.storage_source import StorageSource
from aios.knowledge.knowledge_reindex_job import KnowledgeReindexJob
from aios.storage.collection import Collection
from aios.storages.storage_listener import StorageListener


class KnowledgeStorageListener(StorageListener):
    """Indexes again, at once, every switched-on collection that reads a storage whose
    files just changed, so an upload is searchable without waiting for the cron."""

    def __init__(
        self, collections: Collection[KnowledgeCollection], job: KnowledgeReindexJob
    ) -> None:
        self._collections = collections
        self._job = job

    def changed(self, storage: str) -> None:
        for collection in self._collections.all():
            if collection.enabled and any(
                isinstance(s, StorageSource) and s.storage == storage for s in collection.sources
            ):
                self._job.reindex_now(collection)

from aios.entities.knowledge.knowledge_collection import KnowledgeCollection
from aios.entities.knowledge.space_source import SpaceSource
from aios.knowledge.knowledge_reindex_job import KnowledgeReindexJob
from aios.spaces.space_listener import SpaceListener
from aios.storage.collection import Collection


class KnowledgeSpaceListener(SpaceListener):
    """Indexes again, at once, every switched-on collection that reads a space whose
    files just changed, so an upload is searchable without waiting for the cron."""

    def __init__(
        self, collections: Collection[KnowledgeCollection], job: KnowledgeReindexJob
    ) -> None:
        self._collections = collections
        self._job = job

    def changed(self, space: str) -> None:
        for collection in self._collections.all():
            if collection.enabled and any(
                isinstance(s, SpaceSource) and s.space == space for s in collection.sources
            ):
                self._job.reindex_now(collection)

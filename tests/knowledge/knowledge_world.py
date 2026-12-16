from pathlib import Path

from aios.approvals.file_root_guard import FileRootGuard
from aios.common.clock import Clock
from aios.config.knowledge_config import KnowledgeConfig
from aios.entities.conversations.conversation import Conversation
from aios.entities.embeds.embed import Embed
from aios.entities.knowledge.knowledge_collection import KnowledgeCollection
from aios.entities.knowledge.storage_source import StorageSource
from aios.knowledge.chunker import Chunker
from aios.knowledge.folder_walk import FolderWalk
from aios.knowledge.knowledge_access import KnowledgeAccess
from aios.knowledge.knowledge_data_remover import KnowledgeDataRemover
from aios.knowledge.knowledge_indexer import KnowledgeIndexer
from aios.knowledge.knowledge_paths import KnowledgePaths
from aios.knowledge.knowledge_reindex_job import KnowledgeReindexJob
from aios.knowledge.knowledge_search import KnowledgeSearch
from aios.knowledge.knowledge_sources import KnowledgeSources
from aios.knowledge.knowledge_status_file import KnowledgeStatusFile
from aios.knowledge.knowledge_storage_listener import KnowledgeStorageListener
from aios.knowledge.path_source_reader import PathSourceReader
from aios.knowledge.storage_source_reader import StorageSourceReader
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.document_store import DocumentStore
from aios.users.audience import Audience
from tests.knowledge.fake_embedder import FakeEmbedder
from tests.storages.storage_world import StorageWorld


class KnowledgeWorld:
    """The real knowledge stack over a temp data dir, with `FakeEmbedder` for the
    model. `data` is the data dir; it is protected like ai-os's own. A collection
    made here reads a storage of its name (`StorageWorld`), told to reindex on change."""

    def __init__(
        self,
        tmp_path: Path,
        store: DocumentStore,
        conversations: Collection[Conversation],
        audience: Audience,
        clock: Clock,
        embeds: Collection[Embed] | None = None,
        max_bytes: int = 5 * 1024**2,
    ) -> None:
        self.data = tmp_path / "data"
        self.conversations = conversations
        self.config = KnowledgeConfig()
        self.collections: Collection[KnowledgeCollection] = Collection(
            CollectionDefinition(name="knowledge", entity=KnowledgeCollection), store
        )
        self.embeds: Collection[Embed] = embeds or Collection(
            CollectionDefinition(name="embeds", entity=Embed), store
        )
        self.paths = KnowledgePaths(self.data / "knowledge")
        self.storages = StorageWorld(self.data, store, conversations, audience, clock)
        self.extractors = self.storages.extractors
        self.embedder = FakeEmbedder()
        self.max_bytes = max_bytes
        walk = FolderWalk(self.extractors, lambda: self.max_bytes)
        self.path_reader = PathSourceReader(FileRootGuard([self.data]), walk)
        self.storage_reader = StorageSourceReader(self.storages.paths, walk, self.storages.links)
        self.sources = KnowledgeSources([self.storage_reader, self.path_reader])
        self.status = KnowledgeStatusFile(self.paths)
        self.search = KnowledgeSearch(self.paths, self.embedder)
        self.remover = KnowledgeDataRemover(self.paths, self.search)
        self.access = KnowledgeAccess(
            self.collections, self.embeds, conversations, audience, self.storages.storages
        )
        self.indexer = KnowledgeIndexer(
            self.paths,
            self.sources,
            self.extractors,
            Chunker(size=400, overlap=60),
            self.embedder,
            self.status,
            clock,
            lambda: self.max_bytes,
        )
        self.job = KnowledgeReindexJob(
            self.collections,
            self.indexer,
            self.status,
            self.embedder,
            clock,
            lambda: self.config,
            lambda: "UTC",
            self.remover,
        )
        self.storages.listeners.append(KnowledgeStorageListener(self.collections, self.job))

    async def collection(self, name: str = "sops", **fields: object) -> KnowledgeCollection:
        defaults: dict[str, object] = {
            "title": "SOPs",
            "agents": ["helpdesk"],
            "available_to": ["everyone"],
            "sources": [StorageSource(storage=name)],
        }
        if self.storages.storages.get(name) is None:
            await self.storages.storage(name)
        return await self.collections.put(KnowledgeCollection(id=name, **{**defaults, **fields}))

    def upload(self, collection: str, name: str, text: str | bytes) -> None:
        """A file in the storage of the collection's name."""
        self.storages.put(collection, name, text)

    def remove(self, collection: str, name: str) -> None:
        (self.storages.paths.files(collection) / name).unlink()

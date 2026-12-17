from pathlib import Path

from aios.common.clock import Clock
from aios.config.storages_config import StoragesConfig
from aios.entities.conversations.conversation import Conversation
from aios.entities.storages.storage import Storage
from aios.knowledge.docx_extractor import DocxExtractor
from aios.knowledge.extractor_registry import ExtractorRegistry
from aios.knowledge.markdown_extractor import MarkdownExtractor
from aios.knowledge.pdf_extractor import PdfExtractor
from aios.knowledge.plain_text_extractor import PlainTextExtractor
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.document_store import DocumentStore
from aios.storages.storage_access import StorageAccess
from aios.storages.storage_data_remover import StorageDataRemover
from aios.storages.storage_files import StorageFiles
from aios.storages.storage_links import StorageLinks
from aios.storages.storage_listener import StorageListener
from aios.storages.storage_paths import StoragePaths
from aios.storages.storage_reader import StorageReader
from aios.users.audience import Audience


class StorageWorld:
    """The real storages over a temp data dir (`data`): their collection, files,
    access and reader. `listeners` may be added to before the first change."""

    def __init__(
        self,
        data: Path,
        store: DocumentStore,
        conversations: Collection[Conversation],
        audience: Audience,
        clock: Clock,
    ) -> None:
        self.config = StoragesConfig()
        self.storages: Collection[Storage] = Collection(
            CollectionDefinition(name="storages", entity=Storage), store
        )
        self.paths = StoragePaths(data / "storages")
        self.links = StorageLinks("https://aios.example")
        self.extractors = ExtractorRegistry(
            [PdfExtractor(), DocxExtractor(), MarkdownExtractor(), PlainTextExtractor()]
        )
        self.listeners: list[StorageListener] = []
        self.files = StorageFiles(
            self.storages, self.paths, clock, lambda: self.config, self.listeners
        )
        self.access = StorageAccess(self.storages, conversations, audience)
        self.reader = StorageReader(self.files, self.extractors)
        self.remover = StorageDataRemover(self.paths)

    async def storage(self, name: str = "docs", **fields: object) -> Storage:
        defaults: dict[str, object] = {
            "title": name.title(),
            "available_to": ["everyone"],
            "writers": ["everyone"],
        }
        return await self.storages.put(Storage(id=name, **{**defaults, **fields}))

    def put(self, storage: str, path: str, data: str | bytes) -> Path:
        """A file put there directly, as on the host: no version, no metadata, no
        listener told."""
        target = self.paths.files(storage) / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data.encode() if isinstance(data, str) else data)
        return target

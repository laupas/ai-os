from pathlib import Path

from aios.common.clock import Clock
from aios.config.spaces_config import SpacesConfig
from aios.entities.conversations.conversation import Conversation
from aios.entities.spaces.space import Space
from aios.knowledge.docx_extractor import DocxExtractor
from aios.knowledge.extractor_registry import ExtractorRegistry
from aios.knowledge.markdown_extractor import MarkdownExtractor
from aios.knowledge.pdf_extractor import PdfExtractor
from aios.knowledge.plain_text_extractor import PlainTextExtractor
from aios.spaces.space_access import SpaceAccess
from aios.spaces.space_data_remover import SpaceDataRemover
from aios.spaces.space_files import SpaceFiles
from aios.spaces.space_links import SpaceLinks
from aios.spaces.space_listener import SpaceListener
from aios.spaces.space_paths import SpacePaths
from aios.spaces.space_reader import SpaceReader
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.document_store import DocumentStore
from aios.users.audience import Audience


class SpaceWorld:
    """The real spaces over a temp data dir (`data`): their collection, files,
    access and reader. `listeners` may be added to before the first change."""

    def __init__(
        self,
        data: Path,
        store: DocumentStore,
        conversations: Collection[Conversation],
        audience: Audience,
        clock: Clock,
    ) -> None:
        self.config = SpacesConfig()
        self.spaces: Collection[Space] = Collection(
            CollectionDefinition(name="spaces", entity=Space), store
        )
        self.paths = SpacePaths(data / "spaces")
        self.links = SpaceLinks("https://aios.example")
        self.extractors = ExtractorRegistry(
            [PdfExtractor(), DocxExtractor(), MarkdownExtractor(), PlainTextExtractor()]
        )
        self.listeners: list[SpaceListener] = []
        self.files = SpaceFiles(self.spaces, self.paths, clock, lambda: self.config, self.listeners)
        self.access = SpaceAccess(self.spaces, conversations, audience)
        self.reader = SpaceReader(self.files, self.extractors)
        self.remover = SpaceDataRemover(self.paths)

    async def space(self, name: str = "docs", **fields: object) -> Space:
        defaults: dict[str, object] = {
            "title": name.title(),
            "available_to": ["everyone"],
            "writers": ["everyone"],
        }
        return await self.spaces.put(Space(id=name, **{**defaults, **fields}))

    def put(self, space: str, path: str, data: str | bytes) -> Path:
        """A file put there directly, as on the host: no version, no metadata, no
        listener told."""
        target = self.paths.files(space) / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data.encode() if isinstance(data, str) else data)
        return target

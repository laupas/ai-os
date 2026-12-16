from pydantic import BaseModel

from aios.entities.knowledge.knowledge_document_error import KnowledgeDocumentError
from aios.entities.knowledge.space_source import SpaceSource
from aios.knowledge.folder_walk import FolderWalk
from aios.knowledge.source_link import SourceLink
from aios.knowledge.source_listing import SourceListing
from aios.knowledge.source_reader import SourceReader
from aios.spaces.space_file_error import SpaceFileError
from aios.spaces.space_links import SpaceLinks
from aios.spaces.space_locator import SpaceLocator
from aios.spaces.space_meta_store import SpaceMetaStore
from aios.spaces.space_path import SpacePath
from aios.spaces.space_paths import SpacePaths


class SpaceSourceReader(SourceReader):
    """A space, or a folder in it: its files as they are on disk, what ai-os keeps
    about them (`.aios`) left out. A passage links to where the source names its
    masters (`link_base`), else to where a sync brought the file from (SharePoint,
    Google Drive), else to the file in the console."""

    def __init__(self, paths: SpacePaths, walk: FolderWalk, links: SpaceLinks) -> None:
        self._paths = paths
        self._locator = SpaceLocator(paths)
        self._meta = SpaceMetaStore(self._locator)
        self._walk = walk
        self._links = links

    @property
    def kind(self) -> str:
        return "space"

    def list(self, collection: str, prefix: str, source: BaseModel) -> SourceListing:
        assert isinstance(source, SpaceSource)
        label = f"{source.space}/{source.folder}".rstrip("/")
        try:
            folder = SpacePath.of(source.folder, root_allowed=True)
            root = (
                self._locator.file(source.space, folder)
                if folder
                else self._paths.files(source.space)
            )
        except (SpaceFileError, ValueError) as exc:
            return SourceListing(
                failed=True, errors=[KnowledgeDocumentError(document=label, error=str(exc))]
            )

        def link(relative: str) -> str | None:
            if source.link_base:
                return SourceLink.of(source.link_base, relative)
            path = f"{folder}/{relative}".lstrip("/")
            meta = self._meta.get(source.space, path)
            if meta is not None and meta.source_url:
                return meta.source_url
            return self._links.of(source.space, path)

        return self._walk.list(root, prefix, source.include, link, label)

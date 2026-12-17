from pydantic import BaseModel

from aios.entities.knowledge.knowledge_document_error import KnowledgeDocumentError
from aios.entities.knowledge.storage_source import StorageSource
from aios.knowledge.folder_walk import FolderWalk
from aios.knowledge.source_link import SourceLink
from aios.knowledge.source_listing import SourceListing
from aios.knowledge.source_reader import SourceReader
from aios.storages.storage_file_error import StorageFileError
from aios.storages.storage_links import StorageLinks
from aios.storages.storage_locator import StorageLocator
from aios.storages.storage_meta_store import StorageMetaStore
from aios.storages.storage_path import StoragePath
from aios.storages.storage_paths import StoragePaths


class StorageSourceReader(SourceReader):
    """A storage, or a folder in it: its files as they are on disk, what ai-os keeps
    about them (`.aios`) left out. A passage links to where the source names its
    masters (`link_base`), else to where a sync brought the file from (SharePoint,
    Google Drive), else to the file in the console."""

    def __init__(self, paths: StoragePaths, walk: FolderWalk, links: StorageLinks) -> None:
        self._paths = paths
        self._locator = StorageLocator(paths)
        self._meta = StorageMetaStore(self._locator)
        self._walk = walk
        self._links = links

    @property
    def kind(self) -> str:
        return "storage"

    def list(self, collection: str, prefix: str, source: BaseModel) -> SourceListing:
        assert isinstance(source, StorageSource)
        label = f"{source.storage}/{source.folder}".rstrip("/")
        try:
            folder = StoragePath.of(source.folder, root_allowed=True)
            root = (
                self._locator.file(source.storage, folder)
                if folder
                else self._paths.files(source.storage)
            )
        except (StorageFileError, ValueError) as exc:
            return SourceListing(
                failed=True, errors=[KnowledgeDocumentError(document=label, error=str(exc))]
            )

        def link(relative: str) -> str | None:
            if source.link_base:
                return SourceLink.of(source.link_base, relative)
            path = f"{folder}/{relative}".lstrip("/")
            meta = self._meta.get(source.storage, path)
            if meta is not None and meta.source_url:
                return meta.source_url
            return self._links.of(source.storage, path)

        return self._walk.list(root, prefix, source.include, link, label)

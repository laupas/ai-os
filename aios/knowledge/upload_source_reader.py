from pydantic import BaseModel

from aios.entities.knowledge.upload_source import UploadSource
from aios.knowledge.knowledge_paths import KnowledgePaths
from aios.knowledge.source_file import SourceFile
from aios.knowledge.source_link import SourceLink
from aios.knowledge.source_listing import SourceListing
from aios.knowledge.source_reader import SourceReader


class UploadSourceReader(SourceReader):
    """The files uploaded to the collection in the console."""

    def __init__(self, paths: KnowledgePaths) -> None:
        self._paths = paths

    @property
    def kind(self) -> str:
        return "upload"

    def list(self, collection: str, prefix: str, source: BaseModel) -> SourceListing:
        assert isinstance(source, UploadSource)
        folder = self._paths.files(collection)
        if not folder.is_dir():
            return SourceListing()
        files = []
        for path in sorted(folder.iterdir()):
            if path.name.startswith(".") or path.is_symlink() or not path.is_file():
                continue
            stat = path.stat()
            files.append(
                SourceFile(
                    key=prefix + path.name,
                    name=path.name,
                    path=path,
                    size=stat.st_size,
                    mtime_ns=stat.st_mtime_ns,
                    link=SourceLink.of(source.link_base, path.name),
                )
            )
        return SourceListing(files=files)

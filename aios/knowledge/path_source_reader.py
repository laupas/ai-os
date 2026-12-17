import os
from pathlib import Path

from pydantic import BaseModel

from aios.approvals.file_root_guard import FileRootGuard
from aios.entities.knowledge.knowledge_document_error import KnowledgeDocumentError
from aios.entities.knowledge.path_source import PathSource
from aios.knowledge.folder_walk import FolderWalk
from aios.knowledge.source_link import SourceLink
from aios.knowledge.source_listing import SourceListing
from aios.knowledge.source_reader import SourceReader


class PathSourceReader(SourceReader):
    """A folder mounted into the container. Refused like a file root for agents
    (`FileRootGuard`: not the data dir, ai-os's code or a system folder); symbolic
    links are not followed, so nothing outside the folder is read."""

    def __init__(self, guard: FileRootGuard, walk: FolderWalk) -> None:
        self._guard = guard
        self._walk = walk

    @property
    def kind(self) -> str:
        return "path"

    def problem(self, path: str) -> str | None:
        """Why `path` cannot be a source, or None; checked on save as well."""
        problem = self._guard.problem(path)
        if problem is not None:
            return problem
        if not os.path.isdir(path):
            return f"{path}: no such folder in the container"
        return None

    def list(self, collection: str, prefix: str, source: BaseModel) -> SourceListing:
        assert isinstance(source, PathSource)
        problem = self.problem(source.path)
        if problem is not None:
            return SourceListing(
                failed=True, errors=[KnowledgeDocumentError(document=source.path, error=problem)]
            )
        return self._walk.list(
            Path(os.path.realpath(source.path)),
            prefix,
            source.include,
            lambda relative: SourceLink.of(source.link_base, relative),
            source.path,
        )

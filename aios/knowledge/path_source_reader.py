import os
from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel

from aios.approvals.file_root_guard import FileRootGuard
from aios.entities.knowledge.knowledge_document_error import KnowledgeDocumentError
from aios.entities.knowledge.path_source import PathSource
from aios.knowledge.extractor_registry import ExtractorRegistry
from aios.knowledge.glob_pattern import GlobPattern
from aios.knowledge.source_file import SourceFile
from aios.knowledge.source_link import SourceLink
from aios.knowledge.source_listing import SourceListing
from aios.knowledge.source_reader import SourceReader

MAX_FILES = 20_000


class PathSourceReader(SourceReader):
    """A folder mounted into the container. Refused like a file root for agents
    (`FileRootGuard`: not the data dir, ai-os's code or a system folder); symbolic
    links are not followed, so nothing outside the folder is read."""

    def __init__(
        self,
        guard: FileRootGuard,
        extractors: ExtractorRegistry,
        max_bytes: Callable[[], int],
    ) -> None:
        self._guard = guard
        self._extractors = extractors
        self._max_bytes = max_bytes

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
        root = Path(os.path.realpath(source.path))
        patterns = [GlobPattern(p) for p in source.include or ["**/*"]]
        listing = SourceListing()
        for folder, dirs, names in os.walk(root, followlinks=False):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for name in sorted(names):
                path = Path(folder) / name
                relative = path.relative_to(root).as_posix()
                if name.startswith(".") or path.is_symlink():
                    continue
                if not any(p.matches(relative) for p in patterns):
                    continue
                if self._extractors.for_name(name) is None:
                    continue
                stat = path.stat()
                if stat.st_size > self._max_bytes():
                    listing.errors.append(
                        KnowledgeDocumentError(document=relative, error="larger than max_file_mb")
                    )
                    continue
                listing.files.append(
                    SourceFile(
                        key=prefix + relative,
                        name=relative,
                        path=path,
                        size=stat.st_size,
                        mtime_ns=stat.st_mtime_ns,
                        link=SourceLink.of(source.link_base, relative),
                    )
                )
                if len(listing.files) >= MAX_FILES:
                    listing.errors.append(
                        KnowledgeDocumentError(
                            document=source.path,
                            error=f"more than {MAX_FILES} files: the rest left out",
                        )
                    )
                    return listing
        return listing

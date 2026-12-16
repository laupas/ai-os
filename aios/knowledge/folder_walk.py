import os
from collections.abc import Callable
from pathlib import Path

from aios.entities.knowledge.knowledge_document_error import KnowledgeDocumentError
from aios.knowledge.extractor_registry import ExtractorRegistry
from aios.knowledge.glob_pattern import GlobPattern
from aios.knowledge.source_file import SourceFile
from aios.knowledge.source_listing import SourceListing

MAX_FILES = 20_000


class FolderWalk:
    """The documents in a folder a source points at: files matching one of the
    patterns and of a kind ai-os reads, no larger than the limit. Hidden files and
    folders are left out and symbolic links are not followed, so nothing outside
    the folder is read. Blocking."""

    def __init__(self, extractors: ExtractorRegistry, max_bytes: Callable[[], int]) -> None:
        self._extractors = extractors
        self._max_bytes = max_bytes

    def list(
        self,
        root: Path,
        prefix: str,
        include: list[str],
        link: Callable[[str], str | None],
        label: str,
    ) -> SourceListing:
        """`link` makes a document's link from its path below `root`; `label`
        names the source in an error."""
        patterns = [GlobPattern(p) for p in include or ["**/*"]]
        listing = SourceListing()
        if not root.is_dir():
            return listing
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
                        link=link(relative),
                    )
                )
                if len(listing.files) >= MAX_FILES:
                    listing.errors.append(
                        KnowledgeDocumentError(
                            document=label, error=f"more than {MAX_FILES} files: the rest left out"
                        )
                    )
                    return listing
        return listing

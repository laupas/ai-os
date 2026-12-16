import os
import re
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

from aios.knowledge.extractor_registry import ExtractorRegistry
from aios.knowledge.knowledge_file_error import KnowledgeFileError
from aios.knowledge.knowledge_paths import KnowledgePaths
from aios.knowledge.uploaded_file import UploadedFile

# A name, not a path: no separators, no leading dot, nothing a shell or a link mangles.
SAFE = re.compile(r"^[^/\\\x00-\x1f\x7f]{1,200}$")


class KnowledgeFiles:
    """The files uploaded to collections, in `<data>/knowledge/<id>/files/`, under
    the name they were uploaded with. Only kinds ai-os can read, checked by their
    bytes as well as their name; the same name again replaces the file."""

    def __init__(self, paths: KnowledgePaths, extractors: ExtractorRegistry) -> None:
        self._paths = paths
        self._extractors = extractors

    def list(self, collection: str) -> list[UploadedFile]:
        folder = self._paths.files(collection)
        if not folder.is_dir():
            return []
        return sorted(
            (
                UploadedFile(
                    name=f.name,
                    size=f.stat().st_size,
                    modified_at=datetime.fromtimestamp(f.stat().st_mtime, UTC),
                )
                for f in folder.iterdir()
                if f.is_file() and not f.name.startswith(".")
            ),
            key=lambda f: f.name.casefold(),
        )

    def save(self, collection: str, name: str, data: bytes) -> UploadedFile:
        name = self.checked_name(name)
        extractor = self._extractors.for_name(name)
        if extractor is None:
            kinds = ", ".join(self._extractors.extensions)
            raise KnowledgeFileError(f"ai-os cannot read {name}: it reads {kinds}")
        if not data:
            raise KnowledgeFileError(f"{name} is empty")
        if not extractor.looks_right(data):
            raise KnowledgeFileError(f"{name} is not what its name says")
        folder = self._paths.files(collection)
        folder.mkdir(parents=True, exist_ok=True)
        partial = folder / f".tmp-{os.getpid()}-{abs(hash(name))}"
        partial.write_bytes(data)
        os.replace(partial, folder / name)
        return next(f for f in self.list(collection) if f.name == name)

    def delete(self, collection: str, name: str) -> None:
        path = self.path(collection, name)
        if not path.is_file():
            raise KnowledgeFileError(f"there is no file {name}")
        path.unlink()

    def path(self, collection: str, name: str) -> Path:
        return self._paths.files(collection) / self.checked_name(name)

    @staticmethod
    def checked_name(name: str) -> str:
        name = unicodedata.normalize("NFC", name.strip())
        if not SAFE.match(name) or name.startswith(".") or name in ("..", "."):
            raise KnowledgeFileError(f"not a file name: {name!r}")
        return name

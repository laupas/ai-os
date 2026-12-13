from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

MARK = "\0"


class FileLayout(ABC):
    """How one collection's documents are laid out as files in the repository."""

    @abstractmethod
    def path(self, doc_id: str) -> str:
        """The document's file, relative to the repository root."""

    @abstractmethod
    def ids(self, root: Path) -> list[str]:
        """The ids of the documents present under `root`."""

    def id_of(self, path: str) -> str | None:
        """The id of the document kept in `path`; None when `path` is none of
        this collection's files."""
        prefix, _, suffix = self.path(MARK).partition(MARK)
        if not (path.startswith(prefix) and path.endswith(suffix)):
            return None
        doc_id = path[len(prefix) : len(path) - len(suffix)]
        return doc_id if doc_id and "/" not in doc_id else None

    @abstractmethod
    def render(self, doc: dict[str, Any]) -> str: ...

    @abstractmethod
    def parse(self, text: str, doc_id: str) -> dict[str, Any]: ...

from pathlib import Path

from aios.entities.knowledge.knowledge_collection import KnowledgeCollection


class KnowledgePaths:
    """Where a collection's data lives: `<data>/knowledge/<id>/` with its index
    (`index.sqlite`, left out of backups and made again), its uploads (`files/`)
    and its status (`status.json`)."""

    INDEX = "index.sqlite"

    def __init__(self, root: Path) -> None:
        self._root = Path(root)

    @property
    def root(self) -> Path:
        return self._root

    def folder(self, name: str) -> Path:
        if not KnowledgeCollection.NAME.match(name):
            raise ValueError(f"not a collection name: {name!r}")
        return self._root / name

    def index(self, name: str) -> Path:
        return self.folder(name) / self.INDEX

    def files(self, name: str) -> Path:
        return self.folder(name) / "files"

    def status(self, name: str) -> Path:
        return self.folder(name) / "status.json"

    def existing(self) -> list[str]:
        """The collections that have a folder, whether or not they still exist."""
        if not self._root.is_dir():
            return []
        return sorted(
            p.name
            for p in self._root.iterdir()
            if p.is_dir() and KnowledgeCollection.NAME.match(p.name)
        )

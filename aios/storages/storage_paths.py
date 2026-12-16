from pathlib import Path

from aios.entities.storages.storage import Storage


class StoragePaths:
    """Where a storage's data lives: `<data>/storages/<id>/` with its files (`files/`,
    plain files anyone can read on the host) and what ai-os keeps about them
    (`.aios/meta/`, `.aios/versions/`)."""

    def __init__(self, root: Path) -> None:
        self._root = Path(root)

    @property
    def root(self) -> Path:
        return self._root

    def folder(self, name: str) -> Path:
        if not Storage.NAME.match(name):
            raise ValueError(f"not a storage name: {name!r}")
        return self._root / name

    def files(self, name: str) -> Path:
        return self.folder(name) / "files"

    def meta(self, name: str) -> Path:
        return self.folder(name) / ".aios" / "meta"

    def versions(self, name: str) -> Path:
        return self.folder(name) / ".aios" / "versions"

    def existing(self) -> list[str]:
        """The storages that have a folder, whether or not they still exist."""
        if not self._root.is_dir():
            return []
        return sorted(
            p.name for p in self._root.iterdir() if p.is_dir() and Storage.NAME.match(p.name)
        )

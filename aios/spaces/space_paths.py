from pathlib import Path

from aios.entities.spaces.space import Space


class SpacePaths:
    """Where a space's data lives: `<data>/spaces/<id>/` with its files (`files/`,
    plain files anyone can read on the host) and what ai-os keeps about them
    (`.aios/meta/`, `.aios/versions/`)."""

    def __init__(self, root: Path) -> None:
        self._root = Path(root)

    @property
    def root(self) -> Path:
        return self._root

    def folder(self, name: str) -> Path:
        if not Space.NAME.match(name):
            raise ValueError(f"not a space name: {name!r}")
        return self._root / name

    def files(self, name: str) -> Path:
        return self.folder(name) / "files"

    def meta(self, name: str) -> Path:
        return self.folder(name) / ".aios" / "meta"

    def versions(self, name: str) -> Path:
        return self.folder(name) / ".aios" / "versions"

    def existing(self) -> list[str]:
        """The spaces that have a folder, whether or not they still exist."""
        if not self._root.is_dir():
            return []
        return sorted(
            p.name for p in self._root.iterdir() if p.is_dir() and Space.NAME.match(p.name)
        )

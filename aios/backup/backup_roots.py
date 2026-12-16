from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from aios.config.settings import Settings


@dataclass(frozen=True)
class BackupRoots:
    """Where the folders a backup holds are on disk. An archive always has one
    layout, `data/...` with the configuration under `data/config/` and the storages
    under `data/storages/`, as when everything was in the data dir; when
    `AIOS_CONFIG_DIR` or `AIOS_STORAGES_DIR` puts one elsewhere, this maps it there.
    So a backup made with one layout restores into the other."""

    data: Path
    config: Path
    storages: Path

    @classmethod
    def of(cls, settings: Settings) -> "BackupRoots":
        return cls(Path(settings.data_dir), settings.config_dir(), settings.storages_dir())

    @classmethod
    def single(cls, data: Path) -> "BackupRoots":
        """Everything in one data dir, as before the configuration and storages could
        have folders of their own."""
        return cls(Path(data), Path(data) / "config", Path(data) / "storages")

    def apart(self) -> dict[str, Path]:
        """The top-level names that live outside the data dir, with their folder."""
        named = {"config": Path(self.config), "storages": Path(self.storages)}
        return {name: root for name, root in named.items() if root != Path(self.data) / name}

    def root_of(self, inside: PurePosixPath) -> tuple[Path, PurePosixPath]:
        """The folder an archive path (relative to `data/`) is unpacked into, and the
        path relative to that folder."""
        top = inside.parts[0] if inside.parts else ""
        apart = self.apart()
        if top in apart:
            return apart[top], PurePosixPath(*inside.parts[1:])
        return Path(self.data), inside

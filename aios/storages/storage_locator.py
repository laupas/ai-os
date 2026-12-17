from pathlib import Path

from aios.storages.storage_file_error import StorageFileError
from aios.storages.storage_path import StoragePath
from aios.storages.storage_paths import StoragePaths


class StorageLocator:
    """Where a path of a storage is on disk, refusing anything that would leave the
    storage: a symbolic link on the way (one put there on the host) is never followed."""

    def __init__(self, paths: StoragePaths) -> None:
        self._paths = paths

    def file(self, storage: str, path: str) -> Path:
        return self._inside(self._paths.files(storage), path)

    def meta(self, storage: str, path: str) -> Path:
        return self._inside(self._paths.meta(storage), path + ".json")

    def versions(self, storage: str, path: str) -> Path:
        return self._inside(self._paths.versions(storage), path)

    @staticmethod
    def _inside(root: Path, path: str) -> Path:
        target = root
        for part in [p for p in path.split("/") if p]:
            target = target / part
            if target.is_symlink():
                raise StorageFileError(
                    f"{StoragePath.name(path)} is a link, which is never followed"
                )
        if not target.resolve().is_relative_to(root.resolve()):
            raise StorageFileError("the path leaves the storage")
        return target

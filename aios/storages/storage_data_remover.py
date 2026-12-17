import logging
import shutil

from aios.storages.storage_paths import StoragePaths

log = logging.getLogger(__name__)


class StorageDataRemover:
    """A storage's files in `<data>/storages/<id>`, deleted with the storage, or moved
    when it is renamed."""

    def __init__(self, paths: StoragePaths) -> None:
        self._paths = paths

    def remove(self, name: str) -> None:
        shutil.rmtree(self._paths.folder(name), ignore_errors=True)
        log.info("storages: files of %s deleted", name)

    def move(self, old: str, new: str) -> None:
        source = self._paths.folder(old)
        target = self._paths.folder(new)
        if source.is_dir() and not target.exists():
            source.rename(target)

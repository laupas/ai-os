import os
import shutil
from pathlib import Path

from aios.entities.storages.storage_file_meta import StorageFileMeta
from aios.storages.storage_locator import StorageLocator


class StorageMetaStore:
    """`StorageFileMeta` per file, as JSON beside the files under `.aios/meta/`
    (`<path>.json`; a folder's files under `<path>/`), moved and deleted with them.
    Blocking."""

    def __init__(self, locator: StorageLocator) -> None:
        self._locator = locator

    def get(self, storage: str, path: str) -> StorageFileMeta | None:
        try:
            return StorageFileMeta.model_validate_json(
                self._locator.meta(storage, path).read_bytes()
            )
        except (OSError, ValueError):
            return None

    def put(self, storage: str, path: str, meta: StorageFileMeta) -> None:
        target = self._locator.meta(storage, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(f".tmp-{os.getpid()}-{target.name}")
        partial.write_text(meta.model_dump_json())
        os.replace(partial, target)

    def delete(self, storage: str, path: str) -> None:
        self._locator.meta(storage, path).unlink(missing_ok=True)
        shutil.rmtree(self._folder(storage, path), ignore_errors=True)

    def move(self, storage: str, old: str, new: str) -> None:
        for source, target in (
            (self._locator.meta(storage, old), self._locator.meta(storage, new)),
            (self._folder(storage, old), self._folder(storage, new)),
        ):
            if source.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                os.replace(source, target)

    def _folder(self, storage: str, path: str) -> Path:
        meta = self._locator.meta(storage, path)
        return meta.with_name(meta.name[: -len(".json")])

import asyncio
import hashlib
import logging
import os
import shutil
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

from aios.common.clock import Clock
from aios.config.storages_config import StoragesConfig
from aios.entities.storages.storage import Storage
from aios.entities.storages.storage_entry import StorageEntry
from aios.entities.storages.storage_file_meta import StorageFileMeta
from aios.entities.storages.storage_version import StorageVersion
from aios.storage.collection import Collection
from aios.storages.storage_author import StorageAuthor
from aios.storages.storage_file_error import StorageFileError
from aios.storages.storage_listener import StorageListener
from aios.storages.storage_locator import StorageLocator
from aios.storages.storage_meta_store import StorageMetaStore
from aios.storages.storage_path import StoragePath
from aios.storages.storage_paths import StoragePaths
from aios.storages.storage_versions import StorageVersions

log = logging.getLogger(__name__)

MAX_LISTED = 2000


class StorageFiles:
    """The files of the storages: listed, read, saved, moved and deleted, one change
    at a time per storage. A file replaced or deleted is kept as a version first
    (`StorageVersions`); every save records who made it (`StorageFileMeta`). Holds to
    `max_file_mb` and to the storage's `max_mb`, and tells the `StorageListener`s after
    each change. Who may do what is not decided here but by `StorageAccess`."""

    def __init__(
        self,
        storages: Collection[Storage],
        paths: StoragePaths,
        clock: Clock,
        config: Callable[[], StoragesConfig],
        listeners: list[StorageListener] | None = None,
    ) -> None:
        self._storages = storages
        self._paths = paths
        self._clock = clock
        self._config = config
        self._listeners = listeners if listeners is not None else []
        self._locator = StorageLocator(paths)
        self._meta = StorageMetaStore(self._locator)
        self._versions = StorageVersions(self._locator, clock, lambda: config().versions)
        self._locks: dict[str, asyncio.Lock] = {}
        self._batches: dict[str, bool] = {}  # storage: changed during the batch

    def max_bytes(self) -> int:
        return self._config().max_file_mb * 1024**2

    async def list(
        self, storage: str, folder: str = "", recursive: bool = False
    ) -> list[StorageEntry]:
        self._storage(storage)
        folder = StoragePath.of(folder, root_allowed=True)
        return await asyncio.to_thread(self._list, storage, folder, recursive)

    async def entry(self, storage: str, path: str) -> StorageEntry | None:
        self._storage(storage)
        path = StoragePath.of(path)
        return await asyncio.to_thread(self._entry, storage, path)

    async def read(self, storage: str, path: str) -> bytes:
        self._storage(storage)
        target = self._existing_file(storage, StoragePath.of(path))
        return await asyncio.to_thread(target.read_bytes)

    def file(self, storage: str, path: str) -> Path:
        """Where the file is, to be served as it is; refused when it is not a file."""
        self._storage(storage)
        return self._existing_file(storage, StoragePath.of(path))

    async def write(
        self, storage: str, path: str, data: bytes, author: StorageAuthor
    ) -> StorageEntry:
        config = self._storage(storage)
        path = StoragePath.of(path)
        if len(data) > self.max_bytes():
            raise StorageFileError(
                f"{StoragePath.name(path)} is larger than {self._config().max_file_mb} MB"
            )
        async with self._lock(storage):
            entry = await asyncio.to_thread(self._write, config, path, data, author)
        self._changed(storage)
        return entry

    async def delete(self, storage: str, path: str, author: StorageAuthor | None = None) -> None:
        self._storage(storage)
        path = StoragePath.of(path)
        keep = author is None or author.synced_from is None
        async with self._lock(storage):
            await asyncio.to_thread(self._delete, storage, path, keep)
        self._changed(storage)

    @asynccontextmanager
    async def batch(self, storage: str) -> AsyncIterator[None]:
        """Many changes told to the listeners once, at the end (a sync's run)."""
        self._batches[storage] = False
        try:
            yield
        finally:
            if self._batches.pop(storage, False):
                self._changed(storage)

    async def make_folder(self, storage: str, path: str) -> StorageEntry:
        self._storage(storage)
        path = StoragePath.of(path)
        async with self._lock(storage):
            target = self._locator.file(storage, path)
            if target.exists():
                raise StorageFileError(f"{path} exists already")
            await asyncio.to_thread(target.mkdir, parents=True)
        return self._entry(storage, path) or self._missing(path)

    async def move(self, storage: str, old: str, new: str) -> StorageEntry:
        self._storage(storage)
        old, new = StoragePath.of(old), StoragePath.of(new)
        if new == old or new.startswith(old + "/"):
            raise StorageFileError(f"{old} cannot be moved into itself")
        async with self._lock(storage):
            await asyncio.to_thread(self._move, storage, old, new)
        self._changed(storage)
        return self._entry(storage, new) or self._missing(new)

    async def versions(self, storage: str, path: str) -> list[StorageVersion]:
        self._storage(storage)
        return await asyncio.to_thread(self._versions.list, storage, StoragePath.of(path))

    async def read_version(self, storage: str, path: str, version: str) -> bytes:
        self._storage(storage)
        found = self._versions.file(storage, StoragePath.of(path), version)
        return await asyncio.to_thread(found.read_bytes)

    async def restore(
        self, storage: str, path: str, version: str, author: StorageAuthor
    ) -> StorageEntry:
        data = await self.read_version(storage, path, version)
        return await self.write(storage, path, data, author)

    def file_paths(self, storage: str) -> set[str]:
        """Every file of the storage, at any depth, without the listing's cap."""
        root = self._paths.files(storage)
        if not root.is_dir():
            return set()
        return {
            f.relative_to(root).as_posix()
            for f in root.rglob("*")
            if f.is_file()
            and not f.is_symlink()
            and not any(p.startswith(".") for p in f.relative_to(root).parts)
        }

    def prune_folders(self, storage: str) -> None:
        """Deletes the empty folders a sync left behind, deepest first."""
        root = self._paths.files(storage)
        if not root.is_dir():
            return
        for folder in sorted((d for d in root.rglob("*") if d.is_dir()), reverse=True):
            if not folder.is_symlink() and not any(folder.iterdir()):
                folder.rmdir()

    def usage(self, storage: str) -> int:
        """Bytes the storage's files take, versions not counted."""
        root = self._paths.files(storage)
        if not root.is_dir():
            return 0
        return sum(f.stat().st_size for f in root.rglob("*") if f.is_file() and not f.is_symlink())

    def _storage(self, name: str) -> Storage:
        storage = self._storages.get(name) if Storage.NAME.match(name or "") else None
        if storage is None:
            raise StorageFileError(f"there is no storage called {name!r}")
        return storage

    def _lock(self, storage: str) -> asyncio.Lock:
        return self._locks.setdefault(storage, asyncio.Lock())

    def _changed(self, storage: str) -> None:
        if storage in self._batches:
            self._batches[storage] = True
            return
        for listener in self._listeners:
            try:
                listener.changed(storage)
            except Exception:  # a listener must not undo a save that happened
                log.exception("storages: a listener failed for %s", storage)

    def _existing_file(self, storage: str, path: str) -> Path:
        target = self._locator.file(storage, path)
        if not target.is_file():
            raise StorageFileError(f"there is no file {path}")
        return target

    @staticmethod
    def _missing(path: str) -> StorageEntry:
        raise StorageFileError(f"there is no file {path}")

    def _list(self, storage: str, folder: str, recursive: bool) -> list[StorageEntry]:
        root = self._locator.file(storage, folder) if folder else self._paths.files(storage)
        if folder and not root.is_dir():
            raise StorageFileError(f"there is no folder {folder}")
        if not root.is_dir():
            return []
        found = root.rglob("*") if recursive else root.iterdir()
        entries = []
        for item in found:
            relative = item.relative_to(self._paths.files(storage)).as_posix()
            if any(p.startswith(".") for p in relative.split("/")) or item.is_symlink():
                continue
            entries.append(self._entry_of(storage, relative, item))
            if len(entries) >= MAX_LISTED:
                break
        return sorted(entries, key=lambda e: (not e.folder, e.path.casefold()))

    def _entry(self, storage: str, path: str) -> StorageEntry | None:
        target = self._locator.file(storage, path)
        if not target.exists() or target.is_symlink():
            return None
        return self._entry_of(storage, path, target)

    def _entry_of(self, storage: str, path: str, item: Path) -> StorageEntry:
        stat = item.stat()
        modified = datetime.fromtimestamp(stat.st_mtime, UTC)
        if item.is_dir():
            return StorageEntry(path=path, name=item.name, folder=True, updated_at=modified)
        meta = self._meta.get(storage, path)
        current = meta is not None and meta.size == stat.st_size
        return StorageEntry(
            path=path,
            name=item.name,
            size=stat.st_size,
            updated_at=meta.updated_at if current and meta else modified,
            updated_by=meta.updated_by if current and meta else None,
            agent=meta.agent if current and meta else None,
            ai_generated=bool(current and meta and meta.ai_generated),
            synced_from=meta.synced_from if current and meta else None,
            source_url=meta.source_url if current and meta else None,
        )

    def _write(
        self, storage: Storage, path: str, data: bytes, author: StorageAuthor
    ) -> StorageEntry:
        target = self._locator.file(storage.id, path)
        if target.is_dir():
            raise StorageFileError(f"{path} is a folder")
        if storage.max_mb is not None:
            old = target.stat().st_size if target.is_file() else 0
            if self.usage(storage.id) - old + len(data) > storage.max_mb * 1024**2:
                raise StorageFileError(
                    f"the storage {storage.id} would hold more than {storage.max_mb} MB"
                )
        for parent in reversed(target.relative_to(self._paths.files(storage.id)).parents):
            folder = self._paths.files(storage.id) / parent
            if folder.exists() and not folder.is_dir():
                raise StorageFileError(f"{parent.as_posix()} is a file, not a folder")
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_file() and author.synced_from is None:
            self._versions.put_aside(storage.id, path, target)
        partial = target.with_name(f".tmp-{os.getpid()}-{target.name}")
        partial.write_bytes(data)
        os.replace(partial, target)
        self._meta.put(
            storage.id,
            path,
            StorageFileMeta(
                size=len(data),
                sha256=hashlib.sha256(data).hexdigest(),
                updated_at=self._clock.now(),
                updated_by=author.user_id,
                agent=author.agent,
                conversation_id=author.conversation_id,
                ai_generated=author.ai_generated,
                synced_from=author.synced_from,
                source_url=author.source_url,
            ),
        )
        log.info("storages: %s saved in %s (%d bytes)", path, storage.id, len(data))
        return self._entry_of(storage.id, path, target)

    def _delete(self, storage: str, path: str, keep_version: bool = True) -> None:
        target = self._locator.file(storage, path)
        if target.is_dir():
            if any(target.iterdir()):
                raise StorageFileError(f"the folder {path} is not empty")
            target.rmdir()
            self._meta.delete(storage, path)
            return
        if not target.is_file():
            raise StorageFileError(f"there is no file {path}")
        if keep_version:
            self._versions.put_aside(storage, path, target)
        target.unlink()
        self._meta.delete(storage, path)
        log.info("storages: %s deleted in %s", path, storage)

    def _move(self, storage: str, old: str, new: str) -> None:
        source = self._locator.file(storage, old)
        target = self._locator.file(storage, new)
        if not source.exists():
            raise StorageFileError(f"there is no file or folder {old}")
        if target.exists():
            raise StorageFileError(f"{new} exists already")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(source, target)
        self._meta.move(storage, old, new)
        self._versions.move(storage, old, new)

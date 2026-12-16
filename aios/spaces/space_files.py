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
from aios.config.spaces_config import SpacesConfig
from aios.entities.spaces.space import Space
from aios.entities.spaces.space_entry import SpaceEntry
from aios.entities.spaces.space_file_meta import SpaceFileMeta
from aios.entities.spaces.space_version import SpaceVersion
from aios.spaces.space_author import SpaceAuthor
from aios.spaces.space_file_error import SpaceFileError
from aios.spaces.space_listener import SpaceListener
from aios.spaces.space_locator import SpaceLocator
from aios.spaces.space_meta_store import SpaceMetaStore
from aios.spaces.space_path import SpacePath
from aios.spaces.space_paths import SpacePaths
from aios.spaces.space_versions import SpaceVersions
from aios.storage.collection import Collection

log = logging.getLogger(__name__)

MAX_LISTED = 2000


class SpaceFiles:
    """The files of the spaces: listed, read, saved, moved and deleted, one change
    at a time per space. A file replaced or deleted is kept as a version first
    (`SpaceVersions`); every save records who made it (`SpaceFileMeta`). Holds to
    `max_file_mb` and to the space's `max_mb`, and tells the `SpaceListener`s after
    each change. Who may do what is not decided here but by `SpaceAccess`."""

    def __init__(
        self,
        spaces: Collection[Space],
        paths: SpacePaths,
        clock: Clock,
        config: Callable[[], SpacesConfig],
        listeners: list[SpaceListener] | None = None,
    ) -> None:
        self._spaces = spaces
        self._paths = paths
        self._clock = clock
        self._config = config
        self._listeners = listeners if listeners is not None else []
        self._locator = SpaceLocator(paths)
        self._meta = SpaceMetaStore(self._locator)
        self._versions = SpaceVersions(self._locator, clock, lambda: config().versions)
        self._locks: dict[str, asyncio.Lock] = {}
        self._batches: dict[str, bool] = {}  # space: changed during the batch

    def max_bytes(self) -> int:
        return self._config().max_file_mb * 1024**2

    async def list(self, space: str, folder: str = "", recursive: bool = False) -> list[SpaceEntry]:
        self._space(space)
        folder = SpacePath.of(folder, root_allowed=True)
        return await asyncio.to_thread(self._list, space, folder, recursive)

    async def entry(self, space: str, path: str) -> SpaceEntry | None:
        self._space(space)
        path = SpacePath.of(path)
        return await asyncio.to_thread(self._entry, space, path)

    async def read(self, space: str, path: str) -> bytes:
        self._space(space)
        target = self._existing_file(space, SpacePath.of(path))
        return await asyncio.to_thread(target.read_bytes)

    def file(self, space: str, path: str) -> Path:
        """Where the file is, to be served as it is; refused when it is not a file."""
        self._space(space)
        return self._existing_file(space, SpacePath.of(path))

    async def write(self, space: str, path: str, data: bytes, author: SpaceAuthor) -> SpaceEntry:
        config = self._space(space)
        path = SpacePath.of(path)
        if len(data) > self.max_bytes():
            raise SpaceFileError(
                f"{SpacePath.name(path)} is larger than {self._config().max_file_mb} MB"
            )
        async with self._lock(space):
            entry = await asyncio.to_thread(self._write, config, path, data, author)
        self._changed(space)
        return entry

    async def delete(self, space: str, path: str, author: SpaceAuthor | None = None) -> None:
        self._space(space)
        path = SpacePath.of(path)
        keep = author is None or author.synced_from is None
        async with self._lock(space):
            await asyncio.to_thread(self._delete, space, path, keep)
        self._changed(space)

    @asynccontextmanager
    async def batch(self, space: str) -> AsyncIterator[None]:
        """Many changes told to the listeners once, at the end (a sync's run)."""
        self._batches[space] = False
        try:
            yield
        finally:
            if self._batches.pop(space, False):
                self._changed(space)

    async def make_folder(self, space: str, path: str) -> SpaceEntry:
        self._space(space)
        path = SpacePath.of(path)
        async with self._lock(space):
            target = self._locator.file(space, path)
            if target.exists():
                raise SpaceFileError(f"{path} exists already")
            await asyncio.to_thread(target.mkdir, parents=True)
        return self._entry(space, path) or self._missing(path)

    async def move(self, space: str, old: str, new: str) -> SpaceEntry:
        self._space(space)
        old, new = SpacePath.of(old), SpacePath.of(new)
        if new == old or new.startswith(old + "/"):
            raise SpaceFileError(f"{old} cannot be moved into itself")
        async with self._lock(space):
            await asyncio.to_thread(self._move, space, old, new)
        self._changed(space)
        return self._entry(space, new) or self._missing(new)

    async def versions(self, space: str, path: str) -> list[SpaceVersion]:
        self._space(space)
        return await asyncio.to_thread(self._versions.list, space, SpacePath.of(path))

    async def read_version(self, space: str, path: str, version: str) -> bytes:
        self._space(space)
        found = self._versions.file(space, SpacePath.of(path), version)
        return await asyncio.to_thread(found.read_bytes)

    async def restore(self, space: str, path: str, version: str, author: SpaceAuthor) -> SpaceEntry:
        data = await self.read_version(space, path, version)
        return await self.write(space, path, data, author)

    def file_paths(self, space: str) -> set[str]:
        """Every file of the space, at any depth, without the listing's cap."""
        root = self._paths.files(space)
        if not root.is_dir():
            return set()
        return {
            f.relative_to(root).as_posix()
            for f in root.rglob("*")
            if f.is_file()
            and not f.is_symlink()
            and not any(p.startswith(".") for p in f.relative_to(root).parts)
        }

    def prune_folders(self, space: str) -> None:
        """Deletes the empty folders a sync left behind, deepest first."""
        root = self._paths.files(space)
        if not root.is_dir():
            return
        for folder in sorted((d for d in root.rglob("*") if d.is_dir()), reverse=True):
            if not folder.is_symlink() and not any(folder.iterdir()):
                folder.rmdir()

    def usage(self, space: str) -> int:
        """Bytes the space's files take, versions not counted."""
        root = self._paths.files(space)
        if not root.is_dir():
            return 0
        return sum(f.stat().st_size for f in root.rglob("*") if f.is_file() and not f.is_symlink())

    def _space(self, name: str) -> Space:
        space = self._spaces.get(name) if Space.NAME.match(name or "") else None
        if space is None:
            raise SpaceFileError(f"there is no space called {name!r}")
        return space

    def _lock(self, space: str) -> asyncio.Lock:
        return self._locks.setdefault(space, asyncio.Lock())

    def _changed(self, space: str) -> None:
        if space in self._batches:
            self._batches[space] = True
            return
        for listener in self._listeners:
            try:
                listener.changed(space)
            except Exception:  # a listener must not undo a save that happened
                log.exception("spaces: a listener failed for %s", space)

    def _existing_file(self, space: str, path: str) -> Path:
        target = self._locator.file(space, path)
        if not target.is_file():
            raise SpaceFileError(f"there is no file {path}")
        return target

    @staticmethod
    def _missing(path: str) -> SpaceEntry:
        raise SpaceFileError(f"there is no file {path}")

    def _list(self, space: str, folder: str, recursive: bool) -> list[SpaceEntry]:
        root = self._locator.file(space, folder) if folder else self._paths.files(space)
        if folder and not root.is_dir():
            raise SpaceFileError(f"there is no folder {folder}")
        if not root.is_dir():
            return []
        found = root.rglob("*") if recursive else root.iterdir()
        entries = []
        for item in found:
            relative = item.relative_to(self._paths.files(space)).as_posix()
            if any(p.startswith(".") for p in relative.split("/")) or item.is_symlink():
                continue
            entries.append(self._entry_of(space, relative, item))
            if len(entries) >= MAX_LISTED:
                break
        return sorted(entries, key=lambda e: (not e.folder, e.path.casefold()))

    def _entry(self, space: str, path: str) -> SpaceEntry | None:
        target = self._locator.file(space, path)
        if not target.exists() or target.is_symlink():
            return None
        return self._entry_of(space, path, target)

    def _entry_of(self, space: str, path: str, item: Path) -> SpaceEntry:
        stat = item.stat()
        modified = datetime.fromtimestamp(stat.st_mtime, UTC)
        if item.is_dir():
            return SpaceEntry(path=path, name=item.name, folder=True, updated_at=modified)
        meta = self._meta.get(space, path)
        current = meta is not None and meta.size == stat.st_size
        return SpaceEntry(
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

    def _write(self, space: Space, path: str, data: bytes, author: SpaceAuthor) -> SpaceEntry:
        target = self._locator.file(space.id, path)
        if target.is_dir():
            raise SpaceFileError(f"{path} is a folder")
        if space.max_mb is not None:
            old = target.stat().st_size if target.is_file() else 0
            if self.usage(space.id) - old + len(data) > space.max_mb * 1024**2:
                raise SpaceFileError(f"the space {space.id} would hold more than {space.max_mb} MB")
        for parent in reversed(target.relative_to(self._paths.files(space.id)).parents):
            folder = self._paths.files(space.id) / parent
            if folder.exists() and not folder.is_dir():
                raise SpaceFileError(f"{parent.as_posix()} is a file, not a folder")
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_file() and author.synced_from is None:
            self._versions.put_aside(space.id, path, target)
        partial = target.with_name(f".tmp-{os.getpid()}-{target.name}")
        partial.write_bytes(data)
        os.replace(partial, target)
        self._meta.put(
            space.id,
            path,
            SpaceFileMeta(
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
        log.info("spaces: %s saved in %s (%d bytes)", path, space.id, len(data))
        return self._entry_of(space.id, path, target)

    def _delete(self, space: str, path: str, keep_version: bool = True) -> None:
        target = self._locator.file(space, path)
        if target.is_dir():
            if any(target.iterdir()):
                raise SpaceFileError(f"the folder {path} is not empty")
            target.rmdir()
            self._meta.delete(space, path)
            return
        if not target.is_file():
            raise SpaceFileError(f"there is no file {path}")
        if keep_version:
            self._versions.put_aside(space, path, target)
        target.unlink()
        self._meta.delete(space, path)
        log.info("spaces: %s deleted in %s", path, space)

    def _move(self, space: str, old: str, new: str) -> None:
        source = self._locator.file(space, old)
        target = self._locator.file(space, new)
        if not source.exists():
            raise SpaceFileError(f"there is no file or folder {old}")
        if target.exists():
            raise SpaceFileError(f"{new} exists already")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(source, target)
        self._meta.move(space, old, new)
        self._versions.move(space, old, new)

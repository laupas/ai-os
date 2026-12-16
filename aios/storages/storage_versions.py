import os
import re
import shutil
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from aios.common.clock import Clock
from aios.entities.storages.storage_version import StorageVersion
from aios.storages.storage_file_error import StorageFileError
from aios.storages.storage_locator import StorageLocator

VERSION_ID = re.compile(r"^\d{8}T\d{12}Z$")


class StorageVersions:
    """Earlier versions of a file, kept under `.aios/versions/<path>/<id><ext>` when
    it is replaced or deleted, at most `keep()` of them, the oldest dropped first.
    The id is the time it was put aside. Blocking."""

    def __init__(self, locator: StorageLocator, clock: Clock, keep: Callable[[], int]) -> None:
        self._locator = locator
        self._clock = clock
        self._keep = keep

    def put_aside(self, storage: str, path: str, current: Path) -> None:
        """Keeps a copy of `current` as the newest version of `path`."""
        if self._keep() <= 0:
            return
        folder = self._locator.versions(storage, path)
        folder.mkdir(parents=True, exist_ok=True)
        stamp = self._clock.now().astimezone(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        target = folder / (stamp + PurePosixPath(path).suffix)
        partial = folder / f".tmp-{os.getpid()}-{target.name}"
        shutil.copyfile(current, partial)
        os.replace(partial, target)
        for old in self._files(storage, path)[self._keep() :]:
            old.unlink(missing_ok=True)

    def list(self, storage: str, path: str) -> list[StorageVersion]:
        return [
            StorageVersion(
                id=self._id(f),
                size=f.stat().st_size,
                saved_at=datetime.strptime(self._id(f), "%Y%m%dT%H%M%S%fZ").replace(tzinfo=UTC),
            )
            for f in self._files(storage, path)
        ]

    def file(self, storage: str, path: str, version: str) -> Path:
        if not VERSION_ID.match(version):
            raise StorageFileError(f"not a version: {version!r}")
        found = next((f for f in self._files(storage, path) if self._id(f) == version), None)
        if found is None:
            raise StorageFileError(f"{path} has no version {version}")
        return found

    def delete(self, storage: str, path: str) -> None:
        shutil.rmtree(self._locator.versions(storage, path), ignore_errors=True)

    def move(self, storage: str, old: str, new: str) -> None:
        source = self._locator.versions(storage, old)
        target = self._locator.versions(storage, new)
        if source.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(source, target)

    def _files(self, storage: str, path: str) -> list[Path]:
        """Newest first."""
        folder = self._locator.versions(storage, path)
        if not folder.is_dir():
            return []
        return sorted(
            (f for f in folder.iterdir() if f.is_file() and VERSION_ID.match(self._id(f))),
            key=self._id,
            reverse=True,
        )

    @staticmethod
    def _id(file: Path) -> str:
        return file.name.split(".", 1)[0]

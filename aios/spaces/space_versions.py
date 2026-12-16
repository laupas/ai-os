import os
import re
import shutil
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from aios.common.clock import Clock
from aios.entities.spaces.space_version import SpaceVersion
from aios.spaces.space_file_error import SpaceFileError
from aios.spaces.space_locator import SpaceLocator

VERSION_ID = re.compile(r"^\d{8}T\d{12}Z$")


class SpaceVersions:
    """Earlier versions of a file, kept under `.aios/versions/<path>/<id><ext>` when
    it is replaced or deleted, at most `keep()` of them, the oldest dropped first.
    The id is the time it was put aside. Blocking."""

    def __init__(self, locator: SpaceLocator, clock: Clock, keep: Callable[[], int]) -> None:
        self._locator = locator
        self._clock = clock
        self._keep = keep

    def put_aside(self, space: str, path: str, current: Path) -> None:
        """Keeps a copy of `current` as the newest version of `path`."""
        if self._keep() <= 0:
            return
        folder = self._locator.versions(space, path)
        folder.mkdir(parents=True, exist_ok=True)
        stamp = self._clock.now().astimezone(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        target = folder / (stamp + PurePosixPath(path).suffix)
        partial = folder / f".tmp-{os.getpid()}-{target.name}"
        shutil.copyfile(current, partial)
        os.replace(partial, target)
        for old in self._files(space, path)[self._keep() :]:
            old.unlink(missing_ok=True)

    def list(self, space: str, path: str) -> list[SpaceVersion]:
        return [
            SpaceVersion(
                id=self._id(f),
                size=f.stat().st_size,
                saved_at=datetime.strptime(self._id(f), "%Y%m%dT%H%M%S%fZ").replace(tzinfo=UTC),
            )
            for f in self._files(space, path)
        ]

    def file(self, space: str, path: str, version: str) -> Path:
        if not VERSION_ID.match(version):
            raise SpaceFileError(f"not a version: {version!r}")
        found = next((f for f in self._files(space, path) if self._id(f) == version), None)
        if found is None:
            raise SpaceFileError(f"{path} has no version {version}")
        return found

    def delete(self, space: str, path: str) -> None:
        shutil.rmtree(self._locator.versions(space, path), ignore_errors=True)

    def move(self, space: str, old: str, new: str) -> None:
        source = self._locator.versions(space, old)
        target = self._locator.versions(space, new)
        if source.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(source, target)

    def _files(self, space: str, path: str) -> list[Path]:
        """Newest first."""
        folder = self._locator.versions(space, path)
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

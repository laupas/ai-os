from pathlib import Path

from aios.spaces.space_file_error import SpaceFileError
from aios.spaces.space_path import SpacePath
from aios.spaces.space_paths import SpacePaths


class SpaceLocator:
    """Where a path of a space is on disk, refusing anything that would leave the
    space: a symbolic link on the way (one put there on the host) is never followed."""

    def __init__(self, paths: SpacePaths) -> None:
        self._paths = paths

    def file(self, space: str, path: str) -> Path:
        return self._inside(self._paths.files(space), path)

    def meta(self, space: str, path: str) -> Path:
        return self._inside(self._paths.meta(space), path + ".json")

    def versions(self, space: str, path: str) -> Path:
        return self._inside(self._paths.versions(space), path)

    @staticmethod
    def _inside(root: Path, path: str) -> Path:
        target = root
        for part in [p for p in path.split("/") if p]:
            target = target / part
            if target.is_symlink():
                raise SpaceFileError(f"{SpacePath.name(path)} is a link, which is never followed")
        if not target.resolve().is_relative_to(root.resolve()):
            raise SpaceFileError("the path leaves the space")
        return target

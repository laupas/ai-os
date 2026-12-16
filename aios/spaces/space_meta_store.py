import os
import shutil
from pathlib import Path

from aios.entities.spaces.space_file_meta import SpaceFileMeta
from aios.spaces.space_locator import SpaceLocator


class SpaceMetaStore:
    """`SpaceFileMeta` per file, as JSON beside the files under `.aios/meta/`
    (`<path>.json`; a folder's files under `<path>/`), moved and deleted with them.
    Blocking."""

    def __init__(self, locator: SpaceLocator) -> None:
        self._locator = locator

    def get(self, space: str, path: str) -> SpaceFileMeta | None:
        try:
            return SpaceFileMeta.model_validate_json(self._locator.meta(space, path).read_bytes())
        except (OSError, ValueError):
            return None

    def put(self, space: str, path: str, meta: SpaceFileMeta) -> None:
        target = self._locator.meta(space, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(f".tmp-{os.getpid()}-{target.name}")
        partial.write_text(meta.model_dump_json())
        os.replace(partial, target)

    def delete(self, space: str, path: str) -> None:
        self._locator.meta(space, path).unlink(missing_ok=True)
        shutil.rmtree(self._folder(space, path), ignore_errors=True)

    def move(self, space: str, old: str, new: str) -> None:
        for source, target in (
            (self._locator.meta(space, old), self._locator.meta(space, new)),
            (self._folder(space, old), self._folder(space, new)),
        ):
            if source.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                os.replace(source, target)

    def _folder(self, space: str, path: str) -> Path:
        meta = self._locator.meta(space, path)
        return meta.with_name(meta.name[: -len(".json")])

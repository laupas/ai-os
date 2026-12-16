import logging
import shutil

from aios.spaces.space_paths import SpacePaths

log = logging.getLogger(__name__)


class SpaceDataRemover:
    """A space's files in `<data>/spaces/<id>`, deleted with the space, or moved
    when it is renamed."""

    def __init__(self, paths: SpacePaths) -> None:
        self._paths = paths

    def remove(self, name: str) -> None:
        shutil.rmtree(self._paths.folder(name), ignore_errors=True)
        log.info("spaces: files of %s deleted", name)

    def move(self, old: str, new: str) -> None:
        source = self._paths.folder(old)
        target = self._paths.folder(new)
        if source.is_dir() and not target.exists():
            source.rename(target)

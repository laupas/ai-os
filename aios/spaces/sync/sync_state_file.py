import os

from aios.entities.spaces.sync_state import SyncState
from aios.spaces.space_paths import SpacePaths


class SyncStateFile:
    """A space's `SyncState`, as JSON in `.aios/sync.json`, written whole each time."""

    def __init__(self, paths: SpacePaths) -> None:
        self._paths = paths

    def read(self, space: str) -> SyncState:
        try:
            return SyncState.model_validate_json(self._path(space).read_bytes())
        except (OSError, ValueError):
            return SyncState()

    def write(self, space: str, state: SyncState) -> None:
        target = self._path(space)
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(f".tmp-{os.getpid()}-{target.name}")
        partial.write_text(state.model_dump_json())
        os.replace(partial, target)

    def _path(self, space: str):  # type: ignore[no-untyped-def]
        return self._paths.folder(space) / ".aios" / "sync.json"

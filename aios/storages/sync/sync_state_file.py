import os

from aios.entities.storages.sync_state import SyncState
from aios.storages.storage_paths import StoragePaths


class SyncStateFile:
    """A storage's `SyncState`, as JSON in `.aios/sync.json`, written whole each time."""

    def __init__(self, paths: StoragePaths) -> None:
        self._paths = paths

    def read(self, storage: str) -> SyncState:
        try:
            return SyncState.model_validate_json(self._path(storage).read_bytes())
        except (OSError, ValueError):
            return SyncState()

    def write(self, storage: str, state: SyncState) -> None:
        target = self._path(storage)
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(f".tmp-{os.getpid()}-{target.name}")
        partial.write_text(state.model_dump_json())
        os.replace(partial, target)

    def _path(self, storage: str):  # type: ignore[no-untyped-def]
        return self._paths.folder(storage) / ".aios" / "sync.json"

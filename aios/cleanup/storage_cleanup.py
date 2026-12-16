import asyncio
from datetime import UTC, datetime

from aios.cleanup.cleanup_part import CleanupPart
from aios.entities.storages.storage import Storage
from aios.storage.collection import Collection
from aios.storages.storage_data_remover import StorageDataRemover
from aios.storages.storage_paths import StoragePaths


class StorageCleanup(CleanupPart):
    """Deletes the files of storages that no longer exist, once unchanged since
    `before`. Deleting a storage in the console deletes its files at once; this
    catches one deleted in the configuration repository itself, or on another
    branch, and gives time to undo that before the files go."""

    key = "storages"

    def __init__(
        self, storages: Collection[Storage], paths: StoragePaths, remover: StorageDataRemover
    ) -> None:
        self._storages = storages
        self._paths = paths
        self._remover = remover

    async def clean(self, before: datetime) -> int:
        removed = 0
        for name in self._paths.existing():
            if self._storages.get(name) is not None:
                continue
            changed = await asyncio.to_thread(self._last_change, name)
            if changed < before:
                await asyncio.to_thread(self._remover.remove, name)
                removed += 1
        return removed

    def _last_change(self, name: str) -> datetime:
        folder = self._paths.folder(name)
        times = [p.stat().st_mtime for p in folder.rglob("*")] or [folder.stat().st_mtime]
        return datetime.fromtimestamp(max(times), UTC)

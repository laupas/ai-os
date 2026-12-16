import asyncio
from datetime import UTC, datetime

from aios.cleanup.cleanup_part import CleanupPart
from aios.entities.spaces.space import Space
from aios.spaces.space_data_remover import SpaceDataRemover
from aios.spaces.space_paths import SpacePaths
from aios.storage.collection import Collection


class SpaceCleanup(CleanupPart):
    """Deletes the files of spaces that no longer exist, once unchanged since
    `before`. Deleting a space in the console deletes its files at once; this
    catches one deleted in the configuration repository itself, or on another
    branch, and gives time to undo that before the files go."""

    key = "spaces"

    def __init__(
        self, spaces: Collection[Space], paths: SpacePaths, remover: SpaceDataRemover
    ) -> None:
        self._spaces = spaces
        self._paths = paths
        self._remover = remover

    async def clean(self, before: datetime) -> int:
        removed = 0
        for name in self._paths.existing():
            if self._spaces.get(name) is not None:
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

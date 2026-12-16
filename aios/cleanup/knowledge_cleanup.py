import asyncio
from datetime import UTC, datetime

from aios.cleanup.cleanup_part import CleanupPart
from aios.entities.knowledge.knowledge_collection import KnowledgeCollection
from aios.knowledge.knowledge_data_remover import KnowledgeDataRemover
from aios.knowledge.knowledge_paths import KnowledgePaths
from aios.storage.collection import Collection


class KnowledgeCleanup(CleanupPart):
    """Deletes the data folders (index, uploads, status) of knowledge collections
    that no longer exist, once unchanged since `before`. Deleting a collection in
    the console deletes its data at once; this catches one deleted in the
    configuration repository itself, or on another branch."""

    key = "knowledge"

    def __init__(
        self,
        collections: Collection[KnowledgeCollection],
        paths: KnowledgePaths,
        remover: KnowledgeDataRemover,
    ) -> None:
        self._collections = collections
        self._paths = paths
        self._remover = remover

    async def clean(self, before: datetime) -> int:
        removed = 0
        for name in self._paths.existing():
            if self._collections.get(name) is not None:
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

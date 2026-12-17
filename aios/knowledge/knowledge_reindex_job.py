import asyncio
import logging
from collections.abc import Callable
from datetime import datetime
from zoneinfo import ZoneInfo

from croniter import croniter

from aios.bootstrap.background_service import BackgroundService
from aios.common.clock import Clock
from aios.config.knowledge_config import KnowledgeConfig
from aios.entities.knowledge.index_state import IndexState
from aios.entities.knowledge.knowledge_collection import KnowledgeCollection
from aios.entities.knowledge.knowledge_status import KnowledgeStatus
from aios.knowledge.embedder import Embedder
from aios.knowledge.knowledge_data_remover import KnowledgeDataRemover
from aios.knowledge.knowledge_indexer import KnowledgeIndexer
from aios.knowledge.knowledge_status_file import KnowledgeStatusFile
from aios.storage.collection import Collection

log = logging.getLogger(__name__)


class KnowledgeReindexJob(BackgroundService):
    """Keeps every switched-on collection's index current: on the cron times in
    `knowledge`, and at once for a collection that has never been indexed (new, or
    restored from a backup, which leaves indexes out), one whose last run was cut
    off by a restart, and one indexed with another embedding model than the one
    chosen now. Reindex in the console and an upload start a run at once.

    The section is read on every tick, so a change applies without a restart."""

    def __init__(
        self,
        collections: Collection[KnowledgeCollection],
        indexer: KnowledgeIndexer,
        status: KnowledgeStatusFile,
        embedder: Embedder,
        clock: Clock,
        config: Callable[[], KnowledgeConfig],
        timezone: Callable[[], str],
        remover: KnowledgeDataRemover,
        tick_seconds: float = 60,
    ) -> None:
        self._remover = remover
        self._collections = collections
        self._indexer = indexer
        self._status = status
        self._embedder = embedder
        self._clock = clock
        self._config = config
        self._timezone = timezone
        self._tick_seconds = tick_seconds
        self._queued: dict[str, asyncio.Task] = {}
        self._again: set[str] = set()

    async def run(self) -> None:
        while True:
            try:
                await self.tick()
            except Exception:
                log.exception("knowledge: tick failed")
            await asyncio.sleep(self._tick_seconds)

    async def tick(self) -> None:
        for collection in sorted(self._collections.all(), key=lambda c: c.id):
            if collection.enabled and collection.id not in self._queued and self.due(collection):
                await self._indexer.run(collection)

    def due(self, collection: KnowledgeCollection) -> bool:
        status = self._status.read(collection.id)
        if status.last_run_at is None or status.state is IndexState.INDEXING:
            return True
        if status.model != self._model():
            return True
        return self.next_run(status) <= self._clock.now()

    def next_run(self, status: KnowledgeStatus) -> datetime:
        after = (status.last_run_at or self._clock.now()).astimezone(ZoneInfo(self._timezone()))
        return min(croniter(expr, after).get_next(datetime) for expr in self._config().cron)

    def reindex_now(self, collection: KnowledgeCollection) -> None:
        """Starts a run in the background. Asked again while one is going (three
        files uploaded one after the other), one more run follows it: the run going
        on may have listed the files before the newest arrived."""
        if collection.id in self._queued:
            self._again.add(collection.id)
            return
        self._queued[collection.id] = asyncio.create_task(self._run(collection))

    def queued(self, name: str) -> bool:
        return name in self._queued

    async def wait(self, name: str) -> None:
        task = self._queued.get(name)
        if task is not None:
            await asyncio.shield(task)

    async def remove(self, name: str) -> None:
        """Deletes a deleted collection's data, once no run is writing it."""
        task = self._queued.get(name)
        if task is not None:
            task.cancel()
        async with self._indexer.idle():
            self._remover.remove(name)

    async def _run(self, collection: KnowledgeCollection) -> None:
        try:
            while True:
                self._again.discard(collection.id)
                current = self._collections.get(collection.id)
                if current is not None:
                    await self._indexer.run(current)
                if current is None or collection.id not in self._again:
                    return
        finally:
            self._again.discard(collection.id)
            self._queued.pop(collection.id, None)

    def _model(self) -> str | None:
        return self._embedder.model_id() if self._embedder.is_available() else None

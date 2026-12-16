import asyncio
import hashlib
import logging
from collections.abc import Callable

from aios.common.clock import Clock
from aios.entities.knowledge.index_state import IndexState
from aios.entities.knowledge.knowledge_collection import KnowledgeCollection
from aios.entities.knowledge.knowledge_document_error import KnowledgeDocumentError
from aios.entities.knowledge.knowledge_status import KnowledgeStatus
from aios.knowledge.chunker import Chunker
from aios.knowledge.embedder import Embedder
from aios.knowledge.extractor_registry import ExtractorRegistry
from aios.knowledge.indexed_document import IndexedDocument
from aios.knowledge.knowledge_index import KnowledgeIndex
from aios.knowledge.knowledge_paths import KnowledgePaths
from aios.knowledge.knowledge_sources import KnowledgeSources
from aios.knowledge.knowledge_status_file import KnowledgeStatusFile
from aios.knowledge.source_file import SourceFile

log = logging.getLogger(__name__)

NO_MODEL = (
    "no embedding model is ready (Settings → Knowledge): searched by keywords only "
    "until one is, then indexed again by itself"
)
EMBED_BATCH = 64
PROGRESS_EVERY = 10


class KnowledgeIndexer:
    """Brings a collection's index up to date with its sources, and only as far as
    they changed: a file of the same size and time is skipped, one whose hash did
    not change only gets its new time, a new or changed one is read, cut into
    passages and embedded, and one that is gone loses its passages. A source that
    could not be read at all keeps what it indexed before.

    A file that cannot be read is recorded with its reason and tried again once it
    changes. Another embedding model than the index was made with gives every
    passage a new vector (the text is not read again); without a model the index
    holds text only and is searched by keyword.

    One run at a time, whatever the collection: embedding takes the CPU."""

    def __init__(
        self,
        paths: KnowledgePaths,
        sources: KnowledgeSources,
        extractors: ExtractorRegistry,
        chunker: Chunker,
        embedder: Embedder,
        status: KnowledgeStatusFile,
        clock: Clock,
        max_bytes: Callable[[], int],
    ) -> None:
        self._paths = paths
        self._sources = sources
        self._extractors = extractors
        self._chunker = chunker
        self._embedder = embedder
        self._status = status
        self._clock = clock
        self._max_bytes = max_bytes
        self._lock = asyncio.Lock()

    def idle(self) -> asyncio.Lock:
        """Held, no run is going on: what deleting a collection's data waits for."""
        return self._lock

    async def run(self, collection: KnowledgeCollection) -> KnowledgeStatus:
        async with self._lock:
            started = self._clock.now()
            status = self._status.read(collection.id).model_copy(
                update={"state": IndexState.INDEXING, "processed": 0, "total": 0}
            )
            self._status.write(collection.id, status)
            try:
                status = await self._index(collection, status)
            except Exception as exc:  # noqa: BLE001 - shown in the console, the next run tries again
                log.exception("knowledge: indexing %s failed", collection.id)
                status = status.model_copy(
                    update={"state": IndexState.FAILED, "error": str(exc) or type(exc).__name__}
                )
            ended = self._clock.now()
            status = status.model_copy(
                update={
                    "last_run_at": ended,
                    "duration_seconds": round((ended - started).total_seconds(), 1),
                }
            )
            self._status.write(collection.id, status)
            log.info(
                "knowledge: %s indexed, %d documents, %d passages, %d changed, %d errors",
                collection.id,
                status.documents,
                status.chunks,
                status.changed,
                len(status.errors),
            )
            return status

    async def _index(
        self, collection: KnowledgeCollection, status: KnowledgeStatus
    ) -> KnowledgeStatus:
        index = KnowledgeIndex(self._paths.index(collection.id))
        listings = await asyncio.to_thread(self._sources.list, collection)
        files = [f for listing in listings for f in listing.files]
        errors = [e for listing in listings for e in listing.errors]
        kept = tuple(listing.prefix for listing in listings if listing.failed)
        model = self._embedder.model_id() if self._embedder.is_available() else None
        await self._match_model(index, model)

        known = await asyncio.to_thread(index.documents)
        changed = 0
        status = status.model_copy(update={"total": len(files)})
        for number, file in enumerate(files, start=1):
            read, error = await self._file(index, file, known.get(file.key), model)
            if error is not None:
                errors.append(KnowledgeDocumentError(document=file.name, error=error))
            changed += read
            if number % PROGRESS_EVERY == 0:
                status = status.model_copy(update={"processed": number})
                self._status.write(collection.id, status)

        offered = {f.key for f in files}
        for key in known.keys() - offered:
            if kept and key.startswith(kept):
                continue
            await asyncio.to_thread(index.remove, key)
            changed += 1
        documents, chunks = await asyncio.to_thread(index.counts)
        return status.model_copy(
            update={
                "state": IndexState.READY,
                "documents": documents,
                "chunks": chunks,
                "processed": len(files),
                "changed": changed,
                "model": model,
                "error": None if model else NO_MODEL,
                "errors": errors,
            }
        )

    async def _match_model(self, index: KnowledgeIndex, model: str | None) -> None:
        """Every passage's vector made by `model`, or none at all without one."""
        if await asyncio.to_thread(index.model) == model:
            return
        if model is not None:
            passages = await asyncio.to_thread(index.passages_to_embed)
            for start in range(0, len(passages), EMBED_BATCH):
                batch = passages[start : start + EMBED_BATCH]
                vectors = await self._embedder.passages([text for _, text in batch])
                await asyncio.to_thread(index.set_vectors, [i for i, _ in batch], vectors)
        await asyncio.to_thread(index.set_model, model)

    async def _file(
        self,
        index: KnowledgeIndex,
        file: SourceFile,
        old: IndexedDocument | None,
        model: str | None,
    ) -> tuple[bool, str | None]:
        """Indexes one file if its content changed: whether it was read, and why it
        cannot be, if so."""
        if old is not None and old.size == file.size and old.mtime_ns == file.mtime_ns:
            if (old.name, old.link) != (file.name, file.link):
                await asyncio.to_thread(index.touch, file.key, file.mtime_ns, file.name, file.link)
            return False, old.error
        if file.size > self._max_bytes():
            return False, "larger than max_file_mb"
        data = await asyncio.to_thread(file.path.read_bytes)
        sha256 = hashlib.sha256(data).hexdigest()
        if old is not None and old.sha256 == sha256:
            await asyncio.to_thread(index.touch, file.key, file.mtime_ns, file.name, file.link)
            return False, old.error
        document = IndexedDocument(
            key=file.key,
            name=file.name,
            link=file.link,
            size=file.size,
            mtime_ns=file.mtime_ns,
            sha256=sha256,
        )
        extractor = self._extractors.for_name(file.name)
        try:
            if extractor is None:
                raise ValueError("ai-os cannot read this kind of file")
            units = await asyncio.to_thread(extractor.extract, data)
        except ValueError as exc:
            failed = document.model_copy(update={"error": str(exc)})
            await asyncio.to_thread(index.put, failed, [], None)
            return True, str(exc)
        chunks = self._chunker.chunks(units)
        vectors = None
        if model is not None and chunks:
            texts = [KnowledgeIndex.embedding_text(file.name, c.section, c.text) for c in chunks]
            vectors = await self._embedder.passages(texts)
        await asyncio.to_thread(index.put, document, chunks, vectors)
        return True, None

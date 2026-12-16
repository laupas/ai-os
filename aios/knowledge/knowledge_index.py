import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from aios.knowledge.chunk import Chunk
from aios.knowledge.indexed_document import IndexedDocument
from aios.knowledge.stored_chunk import StoredChunk

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS documents (
    key TEXT PRIMARY KEY, name TEXT NOT NULL, link TEXT, size INTEGER NOT NULL,
    mtime_ns INTEGER NOT NULL, sha256 TEXT NOT NULL, chunks INTEGER NOT NULL, error TEXT
);
CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY, document TEXT NOT NULL, ordinal INTEGER NOT NULL,
    page INTEGER, section TEXT, text TEXT NOT NULL, embedding BLOB
);
CREATE INDEX IF NOT EXISTS chunks_document ON chunks(document);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    text, name, section, tokenize = 'unicode61 remove_diacritics 2'
);
"""


class KnowledgeIndex:
    """One collection's index: an SQLite file with its documents, their passages,
    each passage's vector (float32, as a blob) and an FTS5 table for keyword search
    (BM25). Blocking: run it in a thread, one writer at a time (`KnowledgeIndexer`).

    No WAL, so it also works on a network share (Azure Files), where SQLite's
    shared memory does not."""

    def __init__(self, path: Path) -> None:
        self._path = Path(path)

    @property
    def exists(self) -> bool:
        return self._path.is_file()

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self._path, timeout=30)
        try:
            db.execute("PRAGMA journal_mode=DELETE")
            db.executescript(SCHEMA)
            with db:
                yield db
        finally:
            db.close()

    def model(self) -> str | None:
        with self._db() as db:
            row = db.execute("SELECT value FROM meta WHERE key = 'model'").fetchone()
        return row[0] if row else None

    def set_model(self, model: str | None) -> None:
        with self._db() as db:
            db.execute("INSERT OR REPLACE INTO meta VALUES ('model', ?)", (model,))
            if model is None:
                db.execute("UPDATE chunks SET embedding = NULL")

    def documents(self) -> dict[str, IndexedDocument]:
        with self._db() as db:
            rows = db.execute(
                "SELECT key, name, link, size, mtime_ns, sha256, chunks, error FROM documents"
            ).fetchall()
        fields = ("key", "name", "link", "size", "mtime_ns", "sha256", "chunks", "error")
        return {r[0]: IndexedDocument(**dict(zip(fields, r, strict=True))) for r in rows}

    def put(
        self, document: IndexedDocument, chunks: list[Chunk], vectors: np.ndarray | None
    ) -> None:
        """The document and its passages, replacing whatever it had before."""
        with self._db() as db:
            self._delete(db, document.key)
            db.execute(
                "INSERT INTO documents VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    document.key,
                    document.name,
                    document.link,
                    document.size,
                    document.mtime_ns,
                    document.sha256,
                    len(chunks),
                    document.error,
                ),
            )
            for ordinal, chunk in enumerate(chunks):
                blob = (
                    vectors[ordinal].astype(np.float32).tobytes() if vectors is not None else None
                )
                cursor = db.execute(
                    "INSERT INTO chunks (document, ordinal, page, section, text, embedding) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (document.key, ordinal, chunk.page, chunk.section, chunk.text, blob),
                )
                db.execute(
                    "INSERT INTO chunks_fts (rowid, text, name, section) VALUES (?, ?, ?, ?)",
                    (cursor.lastrowid, chunk.text, document.name, chunk.section or ""),
                )

    def touch(self, key: str, mtime_ns: int, name: str, link: str | None) -> None:
        """The same content under a new time (or link): nothing to read again."""
        with self._db() as db:
            db.execute(
                "UPDATE documents SET mtime_ns = ?, name = ?, link = ? WHERE key = ?",
                (mtime_ns, name, link, key),
            )

    def remove(self, key: str) -> None:
        with self._db() as db:
            self._delete(db, key)

    def passages_to_embed(self) -> list[tuple[int, str]]:
        """Every passage with its document's name and section in front: what its
        vector is made from."""
        with self._db() as db:
            rows = db.execute(
                "SELECT c.id, d.name, c.section, c.text FROM chunks c "
                "JOIN documents d ON d.key = c.document ORDER BY c.id"
            ).fetchall()
        return [(r[0], self.embedding_text(r[1], r[2], r[3])) for r in rows]

    def set_vectors(self, ids: list[int], vectors: np.ndarray) -> None:
        with self._db() as db:
            db.executemany(
                "UPDATE chunks SET embedding = ? WHERE id = ?",
                [(vectors[i].astype(np.float32).tobytes(), cid) for i, cid in enumerate(ids)],
            )

    def vectors(self) -> tuple[np.ndarray, np.ndarray]:
        """The ids of the passages that have a vector, and the vectors as rows."""
        with self._db() as db:
            rows = db.execute(
                "SELECT id, embedding FROM chunks WHERE embedding IS NOT NULL ORDER BY id"
            ).fetchall()
        if not rows:
            return np.zeros(0, dtype=np.int64), np.zeros((0, 0), dtype=np.float32)
        ids = np.array([r[0] for r in rows], dtype=np.int64)
        return ids, np.vstack([np.frombuffer(r[1], dtype=np.float32) for r in rows])

    def keyword(self, match: str, limit: int) -> list[int]:
        """Passage ids for an FTS5 query, best first (BM25)."""
        if not match:
            return []
        with self._db() as db:
            try:
                rows = db.execute(
                    "SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH ? "
                    "ORDER BY bm25(chunks_fts, 1.0, 2.0, 1.5) LIMIT ?",
                    (match, limit),
                ).fetchall()
            except sqlite3.OperationalError:
                return []
        return [r[0] for r in rows]

    def chunks(self, ids: list[int]) -> list[StoredChunk]:
        """Those passages, in the order asked for."""
        if not ids:
            return []
        with self._db() as db:
            marks = ",".join("?" * len(ids))
            rows = db.execute(
                "SELECT c.id, c.document, d.name, d.link, c.page, c.section, c.text "
                f"FROM chunks c JOIN documents d ON d.key = c.document WHERE c.id IN ({marks})",
                ids,
            ).fetchall()
        fields = ("id", "document", "name", "link", "page", "section", "text")
        found = {r[0]: StoredChunk(**dict(zip(fields, r, strict=True))) for r in rows}
        return [found[i] for i in ids if i in found]

    def counts(self) -> tuple[int, int]:
        """Documents read, and passages."""
        with self._db() as db:
            documents = db.execute("SELECT COUNT(*) FROM documents WHERE error IS NULL").fetchone()
            chunks = db.execute("SELECT COUNT(*) FROM chunks").fetchone()
        return documents[0], chunks[0]

    @staticmethod
    def embedding_text(name: str, section: str | None, text: str) -> str:
        return "\n".join(part for part in (name, section, text) if part)

    @staticmethod
    def _delete(db: sqlite3.Connection, key: str) -> None:
        db.execute(
            "DELETE FROM chunks_fts WHERE rowid IN (SELECT id FROM chunks WHERE document = ?)",
            (key,),
        )
        db.execute("DELETE FROM chunks WHERE document = ?", (key,))
        db.execute("DELETE FROM documents WHERE key = ?", (key,))

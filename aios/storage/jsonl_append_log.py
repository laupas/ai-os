import asyncio
import json
import logging
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from aios.storage.append_log import AppendLog
from aios.storage.storage_name import StorageName

log = logging.getLogger(__name__)


class JsonlAppendLog(AppendLog):
    """One JSON object per line in `<root>/<log>.jsonl`.

    A crash can leave a torn last line; it is skipped when reading, so everything
    before it stays readable.
    """

    def __init__(self, root: Path) -> None:
        self._root = Path(root)
        # Held while appending and while rewriting, so no append is lost to a rewrite.
        self._lock = threading.Lock()

    async def append(self, log_name: str, record: dict[str, Any]) -> None:
        line = json.dumps(record, ensure_ascii=False, default=str) + "\n"
        await asyncio.to_thread(self._append, self._file(log_name), line)

    async def remove_where(
        self, log_name: str, predicate: Callable[[dict[str, Any]], bool]
    ) -> list[dict[str, Any]]:
        return await asyncio.to_thread(self._remove_where, self._file(log_name), predicate)

    def _remove_where(
        self, path: Path, predicate: Callable[[dict[str, Any]], bool]
    ) -> list[dict[str, Any]]:
        with self._lock:
            if not path.exists():
                return []
            removed: list[dict[str, Any]] = []
            kept: list[str] = []
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    kept.append(line)  # not ours to judge: left as it is
                    continue
                if predicate(record):
                    removed.append(record)
                else:
                    kept.append(line)
            if not removed:
                return []
            if not kept:
                self._delete(path)
                return removed
            fresh = path.with_name(path.name + ".new")
            fresh.write_text("".join(f"{line}\n" for line in kept), encoding="utf-8")
            fresh.replace(path)
            return removed

    async def read_all(self, log_name: str) -> list[dict[str, Any]]:
        return await asyncio.to_thread(self._read, self._file(log_name))

    async def delete(self, log_name: str) -> None:
        await asyncio.to_thread(self._delete, self._file(log_name))

    def _delete(self, path: Path) -> None:
        path.unlink(missing_ok=True)
        # A conversation's log is alone in its folder; drop the folder when empty.
        if path.parent != self._root and path.parent.exists() and not any(path.parent.iterdir()):
            path.parent.rmdir()

    def _file(self, log_name: str) -> Path:
        return self._root / f"{StorageName.check_path(log_name)}.jsonl"

    def _append(self, path: Path, line: str) -> None:
        with self._lock:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as handle:
                handle.write(line)

    @staticmethod
    def _read(path: Path) -> list[dict[str, Any]]:
        if not path.exists():
            return []
        records = []
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                log.warning("skipping unreadable line %d in %s", number, path)
        return records

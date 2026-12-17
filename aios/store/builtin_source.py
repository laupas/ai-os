from pathlib import Path

import yaml

from aios.store.store_history_entry import StoreHistoryEntry
from aios.store.store_listing import StoreListing
from aios.store.store_ref import StoreRef
from aios.store.store_source_reader import StoreSourceReader

HISTORY = "history.yaml"


class BuiltinSource:
    """The agents ai-os cannot do without, shipped in the image (`builtin/`) and laid
    out like any store source, so they are installed, recorded and updated like a
    Store item. Unlike a source in aios.yaml it is never fetched, never removed, and
    it is trusted: it is part of ai-os itself.

    `history.yaml` holds every version an installation may hold of them, and of the
    agents and skill that moved to the templates, so an installation made before
    they were recorded can tell an unchanged one from one changed here."""

    URL = "builtin:ai-os"

    def __init__(self, root: Path, reader: StoreSourceReader) -> None:
        self._root = Path(root)
        self._reader = reader

    def listing(self) -> StoreListing:
        if not self._root.is_dir():
            return StoreListing(url=self.URL, name="ai-os", error=f"{self._root} is missing")
        return self._reader.read(self._root, StoreListing(url=self.URL))

    def history(self) -> dict[StoreRef, list[StoreHistoryEntry]]:
        file = self._root / HISTORY
        data = yaml.safe_load(file.read_text("utf-8")) if file.is_file() else None
        return {
            StoreRef.parse(key): [StoreHistoryEntry.model_validate(e) for e in entries]
            for key, entries in (data or {}).items()
        }

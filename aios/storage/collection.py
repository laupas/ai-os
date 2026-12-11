from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from aios.storage.collection_definition import CollectionDefinition
from aios.storage.document_store import DocumentStore


class Collection[T: BaseModel]:
    """Typed access to one collection, with every document held in memory.

    `load()` reads the collection once at startup; every write goes to the store
    and the in-memory copy, so lookups never touch the disk. Entities need an `id`.

    `index()` adds a lookup by key (e.g. a conversation by where it lives), kept up
    to date with every write, so a frequent search is not a scan of everything.
    """

    def __init__(self, definition: CollectionDefinition, store: DocumentStore) -> None:
        self._definition = definition
        self._store = store
        self._items: dict[str, T] = {}
        self._indexes: dict[str, tuple[Callable[[T], list[str]], dict[str, set[str]]]] = {}

    @property
    def definition(self) -> CollectionDefinition:
        return self._definition

    @property
    def name(self) -> str:
        return self._definition.name

    async def load(self) -> None:
        documents = await self._store.list(self.name)
        items: dict[str, T] = {}
        for document in documents:
            item = self.parse(document)
            items[item.id] = item  # type: ignore[attr-defined]
        # Swapped in whole: a document that fails to parse leaves the old set intact.
        self._items = items
        for name, (keys, _) in list(self._indexes.items()):
            self._indexes[name] = (keys, self._built(keys))

    def index(self, name: str, keys: Callable[[T], list[str]]) -> None:
        """Adds (or replaces) a lookup: `keys` names the keys an item is found by."""
        self._indexes[name] = (keys, self._built(keys))

    def has_index(self, name: str) -> bool:
        return name in self._indexes

    def lookup(self, name: str, key: str) -> list[T]:
        """The items `index(name)` finds under `key`."""
        _, entries = self._indexes[name]
        return [self._items[i] for i in entries.get(key, ()) if i in self._items]

    def parse(self, document: dict[str, Any]) -> T:
        return self._definition.entity.model_validate(document)  # type: ignore[return-value]

    def get(self, item_id: str) -> T | None:
        return self._items.get(item_id)

    def all(self) -> list[T]:
        return list(self._items.values())

    def find(self, predicate: Callable[[T], bool]) -> T | None:
        return next((i for i in self._items.values() if predicate(i)), None)

    def filter(self, predicate: Callable[[T], bool]) -> list[T]:
        return [i for i in self._items.values() if predicate(i)]

    def is_empty(self) -> bool:
        return not self._items

    async def put(self, item: T) -> T:
        item_id: str = item.id  # type: ignore[attr-defined]
        await self._store.put(self.name, item_id, item.model_dump(mode="json"))
        old = self._items.get(item_id)
        self._items[item_id] = item
        self._reindex(item_id, old, item)
        return item

    async def delete(self, item_id: str) -> None:
        await self._store.delete(self.name, item_id)
        old = self._items.pop(item_id, None)
        self._reindex(item_id, old, None)

    def _built(self, keys: Callable[[T], list[str]]) -> dict[str, set[str]]:
        entries: dict[str, set[str]] = {}
        for item_id, item in self._items.items():
            for key in keys(item):
                entries.setdefault(key, set()).add(item_id)
        return entries

    def _reindex(self, item_id: str, old: T | None, new: T | None) -> None:
        for keys, entries in self._indexes.values():
            for key in keys(old) if old is not None else []:
                ids = entries.get(key)
                if ids is not None:
                    ids.discard(item_id)
                    if not ids:
                        del entries[key]
            for key in keys(new) if new is not None else []:
                entries.setdefault(key, set()).add(item_id)

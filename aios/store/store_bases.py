from typing import Any

import yaml

from aios.config_repo.git_document_store import GitDocumentStore
from aios.store.store_kind import StoreKind
from aios.store.store_ref import StoreRef

FOLDER = ".aios-store"
MERGED = frozenset({StoreKind.AGENT, StoreKind.SKILL})
"""What an update merges with the changes made here: what holds text people edit.
A connector's config is the installation's own after a save (its secrets become
Variables), so a connector is replaced as before."""


class StoreBases:
    """The document each agent or skill was installed or last updated as, as its
    source offered it: the common ancestor an update merges the changes made here
    against (`StoreMerge`). One file per item in the configuration repository,
    `.aios-store/<kind>/<id>/base.yaml`, written inside the install's commit."""

    def __init__(self, config_store: GitDocumentStore) -> None:
        self._store = config_store

    def get(self, ref: StoreRef) -> dict[str, Any] | None:
        if ref.kind not in MERGED:
            return None
        text = self._store.read_file(self._path(ref))
        try:
            data = yaml.safe_load(text) if text else None
        except yaml.YAMLError:
            return None
        return data if isinstance(data, dict) else None

    async def put(self, ref: StoreRef, document: dict[str, Any]) -> None:
        if ref.kind not in MERGED:
            return
        text = yaml.safe_dump(document, allow_unicode=True, sort_keys=False, width=1000)
        await self._store.write_file(self._path(ref), text, "")

    async def forget(self, ref: StoreRef) -> None:
        if ref.kind in MERGED:
            await self._store.remove_folder(self._folder(ref), "")

    async def rename(self, old: StoreRef, new: StoreRef) -> None:
        base = self.get(old)
        if base is not None:
            await self.put(new, base)
            await self.forget(old)

    def _folder(self, ref: StoreRef) -> str:
        return f"{FOLDER}/{ref.kind.value}/{ref.id}"

    def _path(self, ref: StoreRef) -> str:
        return f"{self._folder(ref)}/base.yaml"

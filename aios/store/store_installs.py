import logging
from typing import Any

import yaml
from pydantic import ValidationError

from aios.common.clock import Clock
from aios.config_repo.git_document_store import GitDocumentStore
from aios.entities.store.store_install_record import StoreInstallRecord
from aios.entities.users.user import User
from aios.store.store_bases import StoreBases
from aios.store.store_error import StoreError
from aios.store.store_item import StoreItem
from aios.store.store_ref import StoreRef

log = logging.getLogger(__name__)

RECORDS = ".aios-store.yaml"


class StoreInstalls:
    """Where each item installed from the Store came from, and its version, in one
    file of the configuration repository, so a branch or a clone knows it too. An
    item made by hand, or installed before versions were kept, has no record.

    A record that does not read is skipped, and written back as it was: one bad
    entry never costs the others theirs. A file that is no YAML at all is not
    overwritten; installs wait until it is fixed."""

    def __init__(
        self, config_store: GitDocumentStore, clock: Clock, bases: StoreBases | None = None
    ) -> None:
        self._store = config_store
        self._clock = clock
        self.bases = bases or StoreBases(config_store)
        """What each agent and skill was installed as, which an update merges against."""

    def get(self, ref: StoreRef) -> StoreInstallRecord | None:
        return self._all().get(str(ref))

    def all(self) -> dict[StoreRef, StoreInstallRecord]:
        records = {}
        for key, record in self._all().items():
            try:
                records[StoreRef.parse(key)] = record
            except ValueError:
                continue
        return records

    async def record(self, items: list[StoreItem], user: User) -> None:
        """Written with the install, inside its commit: where each came from, and
        the document it came as."""
        records = self._all()
        for item in items:
            records[str(item.ref)] = StoreInstallRecord(
                source=item.source,
                version=item.meta.version,
                installed_at=self._clock.now(),
                installed_by=user.name,
                copy_of=item.copy_of,
            )
        await self._write(records)
        for item in items:
            await self.bases.put(item.ref, item.document)

    async def link(
        self,
        ref: StoreRef,
        source: str,
        version: str | None,
        base: dict[str, Any] | None,
        user: User,
    ) -> None:
        """Records an item that is here already as installed from `source` at
        `version`, with `base` as what it came as (None: unknown), without changing it."""
        records = self._all()
        records[str(ref)] = StoreInstallRecord(
            source=source, version=version, installed_at=self._clock.now(), installed_by=user.name
        )
        await self._write(records)
        if base is not None:
            await self.bases.put(ref, base)

    async def _write(self, records: dict[str, StoreInstallRecord]) -> None:
        raw = self._raw()
        if raw is None:
            raise StoreError(
                f"{RECORDS} in the configuration repository does not read; fix it first"
            )
        unread = {k: v for k, v in raw.items() if k not in self._all() and k not in records}
        data: dict[str, Any] = {
            k: v.model_dump(mode="json", exclude={"copy_of"} if v.copy_of is None else set())
            for k, v in sorted(records.items())
        }
        data.update(unread)
        text = yaml.safe_dump(data, allow_unicode=True, sort_keys=False) if data else ""
        await self._store.write_file(RECORDS, text, "")

    async def forget(self, refs: list[StoreRef]) -> None:
        """Written with the uninstall, inside its commit."""
        records = self._all()
        if not any(str(r) in records for r in refs):
            return
        for ref in refs:
            records.pop(str(ref), None)
        await self._write(records)
        for ref in refs:
            await self.bases.forget(ref)

    async def rename(self, old: StoreRef, new: StoreRef) -> None:
        """The record of an item renamed here, under its new name; it still knows
        the name its source offers it under (`copy_of`)."""
        records = self._all()
        record = records.pop(str(old), None)
        if record is None:
            return
        records[str(new)] = record.model_copy(update={"copy_of": record.copy_of or old.id})
        await self._write(records)
        await self.bases.rename(old, new)

    def _raw(self) -> dict[str, Any] | None:
        """The file's entries as written; None when it is no mapping of YAML."""
        try:
            data = yaml.safe_load(self._store.read_file(RECORDS) or "") or {}
        except yaml.YAMLError:
            return None
        return {str(k): v for k, v in data.items()} if isinstance(data, dict) else None

    def _all(self) -> dict[str, StoreInstallRecord]:
        records: dict[str, StoreInstallRecord] = {}
        for key, value in (self._raw() or {}).items():
            try:
                records[key] = StoreInstallRecord.model_validate(value)
            except ValidationError as exc:
                log.warning("store: the record of %s does not read, skipped: %s", key, exc)
        return records

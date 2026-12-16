import asyncio
import logging
from typing import Any

from pydantic import ValidationError

from aios.bootstrap.startup_step import StartupStep
from aios.config_repo.git_document_store import GitDocumentStore
from aios.entities.triggers.trigger import Trigger
from aios.storage.collection import Collection
from aios.triggers.trigger_name import TriggerName

log = logging.getLogger(__name__)

COLLECTION = "triggers"


class TriggerNamesMigration(StartupStep):
    """Until 2026-12-15 a trigger was `triggers/<random id>.yaml` with a `name` in
    it. Now its name is its id and its file, as for agents and skills. Each file
    that still holds a `name` moves to `triggers/<name>.yaml` (`TriggerName`, made
    unique), keeping its old id in `aliases`, so a webhook called by it and usage
    recorded under it still find the trigger. When it last fired moves with it.

    One commit on the checked-out branch; another branch moves once it is checked
    out and ai-os starts. Nothing to do once every file is moved.
    """

    def __init__(self, store: GitDocumentStore, triggers: Collection[Trigger]) -> None:
        self._store = store
        self._triggers = triggers

    async def run(self) -> None:
        if not await asyncio.to_thread(self._store.repo.exists):
            return
        documents = await self._store.list(COLLECTION)
        named = [d for d in documents if "name" in d]
        if not named:
            return
        taken = {str(d["id"]) for d in documents if "name" not in d}
        moved = 0
        async with self._store.batch("Triggers are named by their file"):
            for document in sorted(named, key=lambda d: str(d["id"])):
                moved += await self._move(document, taken)
        await self._triggers.load()
        log.info("named %d triggers by their file", moved)

    async def _move(self, document: dict[str, Any], taken: set[str]) -> int:
        old = str(document["id"])
        new = TriggerName.unused(str(document["name"]), taken)
        taken.add(new)
        data = {k: v for k, v in document.items() if k != "name"}
        if new != old:
            aliases = [a for a in data.get("aliases") or [] if a != new]
            data = {**data, "id": new, "aliases": [*aliases, old]}
        try:
            trigger = Trigger.model_validate(data)
        except ValidationError as exc:
            log.error("trigger %s cannot be moved to %s: %s", old, new, exc)
            return 0
        await self._store.put(COLLECTION, new, trigger.model_dump(mode="json"))
        if new != old:
            await self._store.delete(COLLECTION, old)
        log.info("trigger %s is %s now", old, new)
        return 1

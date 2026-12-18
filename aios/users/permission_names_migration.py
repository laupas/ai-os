import asyncio
import logging

from aios.bootstrap.startup_step import StartupStep
from aios.config_repo.git_document_store import GitDocumentStore
from aios.entities.users.group import Group
from aios.entities.users.permission import RENAMED
from aios.storage.collection import Collection

log = logging.getLogger(__name__)

COLLECTION = "groups"


class PermissionNamesMigration(StartupStep):
    """Until 2.52.0 three rights had other names: `receive_unapproved` is
    `trusted_recipient`, `manage_users` is `manage_people`, and `manage_variables`
    went into `manage_connectors`. A group still saying an old name is read right
    already (`Permission._missing_`); this writes it back with the new one, so the
    repository says what the console shows. A group that held `manage_variables`
    but not `manage_connectors` gains more than it had, and the log says so.

    One commit on the checked-out branch; nothing to do once no group says an old
    name.
    """

    def __init__(self, store: GitDocumentStore, groups: Collection[Group]) -> None:
        self._store = store
        self._groups = groups

    async def run(self) -> None:
        if not await asyncio.to_thread(self._store.repo.exists):
            return
        stale = [
            d
            for d in await self._store.list(COLLECTION)
            if set(map(str, d.get("permissions") or [])) & RENAMED.keys()
        ]
        if not stale:
            return
        async with self._store.batch("Groups: rights by their new names"):
            for document in stale:
                group = self._groups.get(str(document["id"]))
                if group is None:
                    continue
                old = set(map(str, document.get("permissions") or []))
                if "manage_variables" in old and "manage_connectors" not in old:
                    log.warning(
                        "group %s held manage_variables, which is part of manage_connectors "
                        "now: it may manage connectors too; take the right away if it "
                        "should not",
                        group.id,
                    )
                await self._groups.put(group)
        log.info("wrote %d groups with the new names of their rights", len(stale))

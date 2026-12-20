import asyncio
import logging

from aios.bootstrap.startup_step import StartupStep
from aios.config_repo.git_document_store import GitDocumentStore
from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.storage.collection import Collection
from aios.users.default_groups import DefaultGroups

log = logging.getLogger(__name__)

COLLECTION = "groups"
NEW = {Permission.APPROVE_OWN.value, Permission.APPROVE_TEAM.value}


class ApprovalRightsMigration(StartupStep):
    """Since 2.57.0 tool questions are answered by whom they are asked for
    (`approve_own`) or their team (`approve_team`), and the powerful rights hold
    only while activated. Once:

    - the members group gets `approve_own`, as a new installation has it: each
      member may now say yes to their own agent's tool questions (decided for
      2.57.0, and logged);
    - a group with `approve` but not `administer` gets `approve_own` instead:
      `approve` used to answer anyone's questions and is now guarded (only an
      administrator gives it), which would keep such a group from new users and
      its members from whoever manages people. Who should answer their teams'
      questions gets `approve_team` from an administrator; the log names the group;
    - a group with `administer` gets the rights that came only with it written out
      (all but the powerful ones), so its members keep using them without
      activating anything; each can be taken away afterwards.

    One commit on the checked-out branch; nothing to do once any group names
    `approve_own` or `approve_team`."""

    def __init__(self, store: GitDocumentStore, groups: Collection[Group]) -> None:
        self._store = store
        self._groups = groups

    async def run(self) -> None:
        if not await asyncio.to_thread(self._store.repo.exists):
            return
        documents = await self._store.list(COLLECTION)
        if not documents or any(NEW & set(map(str, d.get("permissions") or [])) for d in documents):
            return
        changed: list[Group] = []
        for group in self._groups.all():
            wanted = set(group.permissions)
            if group.id == DefaultGroups.MEMBER:
                wanted.add(Permission.APPROVE_OWN)
                log.warning(
                    "group %s: its members may now answer their own tool questions "
                    "(approve_own); take the right away if they should not",
                    group.id,
                )
            if Permission.APPROVE in wanted and Permission.ADMINISTER not in wanted:
                wanted = (wanted - {Permission.APPROVE}) | {Permission.APPROVE_OWN}
                log.warning(
                    "group %s held approve, which answered anyone's questions: it has "
                    "approve_own now; give approve_team to whoever answers their teams'",
                    group.id,
                )
            if Permission.ADMINISTER in wanted:
                wanted |= {p for p in Permission.ADMINISTER.implied if not p.powerful}
            if wanted != group.permissions:
                changed.append(group.model_copy(update={"permissions": wanted}))
        if not changed:
            return
        async with self._store.batch("Groups: approval levels and rights on demand"):
            for group in changed:
                await self._groups.put(group)
        log.info(
            "wrote %d groups for approval levels and rights on demand: %s",
            len(changed),
            ", ".join(g.id for g in changed),
        )

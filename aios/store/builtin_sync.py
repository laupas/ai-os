import logging
from collections.abc import Callable

from aios.bootstrap.startup_step import StartupStep
from aios.config.store_config import TEMPLATES
from aios.config_repo.git_document_store import GitDocumentStore
from aios.store.builtin_source import BuiltinSource
from aios.store.store_documents import StoreDocuments
from aios.store.store_history_entry import StoreHistoryEntry
from aios.store.store_installer import StoreInstaller
from aios.store.store_item import StoreItem
from aios.store.store_kind import StoreKind
from aios.store.store_listing import StoreListing
from aios.store.store_ref import StoreRef
from aios.store.store_update_watch import AIOS
from aios.store.store_updater import StoreUpdater
from aios.store.store_version import StoreVersion

log = logging.getLogger(__name__)

UNKNOWN = "0"
"""The version recorded for an item that matches none shipped: changed here, or
older than the history. Any shipped version is newer, so it is offered."""
TEXT = {StoreKind.AGENT: "prompt", StoreKind.SKILL: "content"}


class BuiltinSync(StartupStep):
    """On every start, ai-os's own agents (`BuiltinSource`) as this version ships them:

    - one that is missing is installed: on a new installation all of them, which is
      how it gets them at all;
    - one not recorded yet (an installation from before they were) is recorded at
      the shipped version whose text it still has, with that version as what it came
      as; one whose text matches none is recorded as changed here;
    - one whose recorded version is older is updated, keeping what was changed here
      (`StoreUpdater.merged`). Where that is not possible (both changed the same
      thing, or what it came as is unknown) it is left alone, and the Store page
      offers the update.

    The agents and the skill that moved to the templates (`general`, `log-checker`,
    `message-style`) stay where they are; one still as shipped is recorded as
    installed from the templates, so it gets their updates from then on."""

    def __init__(
        self,
        builtin: BuiltinSource,
        installer: StoreInstaller,
        updater: StoreUpdater,
        config_store: GitDocumentStore,
        sources: Callable[[], list[str]],
    ) -> None:
        self._builtin = builtin
        self._installer = installer
        self._updater = updater
        self._store = config_store
        self._sources = sources

    async def run(self) -> None:
        listing = self._builtin.listing()
        history = self._builtin.history()
        for item in listing.items:
            try:
                await self._keep(listing, item, history.get(item.ref, []))
            except Exception:  # one agent must not keep the others, or ai-os, from starting
                log.exception("builtin: could not bring %s up to date", item.ref)
        if TEMPLATES in self._sources():
            offered = {i.ref for i in listing.items}
            for ref, versions in history.items():
                if ref not in offered:
                    await self._record(ref, TEMPLATES, versions, only_if_known=True)

    async def _keep(
        self, listing: StoreListing, item: StoreItem, versions: list[StoreHistoryEntry]
    ) -> None:
        if not self._installer.installed(item):
            await self._installer.install(self._installer.plan(listing, item), AIOS, {})
            log.info("builtin: installed %s %s", item.ref, item.meta.version)
            return
        if self._installer.unlinked(item):
            await self._record(item.ref, BuiltinSource.URL, versions, only_if_known=False)
        record = self._installer.installs.get(item.ref)
        if record is None or record.source != BuiltinSource.URL:
            return
        if not StoreVersion.newer(item.meta.version, record.version):
            return
        plan = self._updater.merged(self._installer.plan(listing, item))
        if plan.merged is None or plan.conflicts:
            why = f"changed here: {', '.join(plan.conflicts)}" if plan.conflicts else "changed here"
            log.warning(
                "builtin: %s %s waits on the Store page (%s)", item.ref, item.meta.version, why
            )
            return
        await self._updater.apply(plan, AIOS, trust_code=False)
        log.info("builtin: updated %s to %s", item.ref, item.meta.version)

    async def _record(
        self, ref: StoreRef, source: str, versions: list[StoreHistoryEntry], only_if_known: bool
    ) -> None:
        """Records an item that is here with no record, at the shipped version it
        still has the text of; `only_if_known` leaves one that matches none alone."""
        local = self._installer.current(ref)
        if local is None or self._installer.installs.get(ref) is not None:
            return
        entry = self._matching(ref, local, versions)
        if entry is None and only_if_known:
            return
        version = entry.version if entry else UNKNOWN
        async with self._store.batch(f"Store: record {ref.kind.value} {ref.id} as {version}"):
            await self._installer.installs.link(
                ref, source, version, entry.document if entry else None, AIOS
            )
        log.info("builtin: recorded %s from %s at %s", ref, source, version)

    @staticmethod
    def _matching(
        ref: StoreRef, local: dict, versions: list[StoreHistoryEntry]
    ) -> StoreHistoryEntry | None:
        """The latest shipped version whose text is what this installation has."""
        field = TEXT.get(ref.kind)
        mine = StoreDocuments.normal(ref.kind, local)
        if field is None or mine is None:
            return None
        found = None
        for entry in versions:
            shipped = StoreDocuments.normal(ref.kind, entry.document)
            if shipped is not None and shipped.get(field) == mine.get(field):
                found = entry
        return found

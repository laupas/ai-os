from aios.entities.users.user import User
from aios.store.store_bases import MERGED
from aios.store.store_connector_copy import StoreConnectorCopy
from aios.store.store_documents import StoreDocuments
from aios.store.store_install_result import StoreInstallResult
from aios.store.store_installer import KEPT_AGENT, StoreInstaller
from aios.store.store_item_gone import StoreItemGone
from aios.store.store_kind import StoreKind
from aios.store.store_merge import StoreMerge
from aios.store.store_plan import StorePlan
from aios.store.store_ref import StoreRef
from aios.store.store_sources import StoreSources

KEPT = {StoreKind.AGENT: frozenset(KEPT_AGENT)}
"""What an update leaves as it is here, merged or not (`StoreInstaller`)."""


class StoreUpdater:
    """Brings an installed item, by the id it has here, to what its source offers
    now, a connector copy included: the console's Update and the scheduled check go
    through here, so both keep the same things of the installation.

    An agent or skill changed here since it was installed keeps those changes: the
    plan carries the new version merged with them (`StoreMerge`), against what it was
    installed as (`StoreBases`). Without that record, or for another kind, the item
    is replaced as before."""

    def __init__(self, sources: StoreSources, installer: StoreInstaller, merge: StoreMerge) -> None:
        self._sources = sources
        self._installer = installer
        self._merge = merge

    async def plan(self, ref: StoreRef) -> StorePlan:
        record = self._installer.records().get(ref)
        if record is None:
            raise StoreItemGone(f"{ref.kind.value} {ref.id} was not installed from the Store")
        offered = StoreRef(kind=ref.kind, id=record.copy_of or ref.id)
        found = await self._sources.find(record.source, offered)
        if found is None:
            raise StoreItemGone(f"its source offers no {offered.kind.value} {offered.id} any more")
        listing, item = found
        if record.copy_of:
            item = StoreConnectorCopy.of(item, ref.id)
        return self.merged(self._installer.plan(listing, item))

    def merged(self, plan: StorePlan) -> StorePlan:
        """`plan` with the changes made here kept, where they can be."""
        item = plan.item
        if item.kind not in MERGED:
            return plan
        if item.kind is StoreKind.AGENT and "permissions" not in item.document:
            return plan  # written before permissions: converted on install, as before
        base = self._installer.installs.bases.get(item.ref)
        local = self._installer.current(item.ref)
        if base is None or local is None:
            return plan
        documents = [StoreDocuments.normal(item.kind, d) for d in (base, local, item.document)]
        if any(d is None for d in documents):
            return plan
        before, mine, theirs = documents
        result = self._merge.merge(before, mine, theirs, KEPT.get(item.kind, frozenset()))  # type: ignore[arg-type]
        return plan.model_copy(update={"merged": result.document, "conflicts": result.conflicts})

    async def apply(
        self, plan: StorePlan, user: User, trust_code: bool, overwrite: bool = False
    ) -> StoreInstallResult:
        return await self._installer.install(
            plan, user, {}, replace=True, trust_code=trust_code, overwrite=overwrite
        )

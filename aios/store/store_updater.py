from aios.entities.users.user import User
from aios.store.store_connector_copy import StoreConnectorCopy
from aios.store.store_install_result import StoreInstallResult
from aios.store.store_installer import StoreInstaller
from aios.store.store_item_gone import StoreItemGone
from aios.store.store_plan import StorePlan
from aios.store.store_ref import StoreRef
from aios.store.store_sources import StoreSources


class StoreUpdater:
    """Brings an installed item, by the id it has here, to what its source offers
    now, a connector copy included: the console's Update and the scheduled check go
    through here, so both keep the same things of the installation."""

    def __init__(self, sources: StoreSources, installer: StoreInstaller) -> None:
        self._sources = sources
        self._installer = installer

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
        return self._installer.plan(listing, item)

    async def apply(self, plan: StorePlan, user: User, trust_code: bool) -> StoreInstallResult:
        return await self._installer.install(plan, user, {}, replace=True, trust_code=trust_code)

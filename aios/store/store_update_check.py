from aios.store.store_installer import StoreInstaller
from aios.store.store_kind import StoreKind
from aios.store.store_listing import StoreListing
from aios.store.store_ref import StoreRef
from aios.store.store_update import StoreUpdate
from aios.store.store_version import StoreVersion


class StoreUpdateCheck:
    """Which items installed from the Store their source offers in a newer version,
    among `listings`. A trigger is never one: it is added anew, never updated."""

    def __init__(self, installer: StoreInstaller) -> None:
        self._installer = installer

    def available(self, listings: list[StoreListing]) -> list[StoreUpdate]:
        by_url = {listing.url: listing for listing in listings}
        updates = []
        for ref, record in sorted(self._installer.records().items(), key=lambda r: str(r[0])):
            listing = by_url.get(record.source)
            if ref.kind is StoreKind.TRIGGER or listing is None:
                continue
            offered = listing.get(StoreRef(kind=ref.kind, id=record.copy_of or ref.id))
            if offered is None or not offered.meta.version:
                continue
            if not StoreVersion.newer(offered.meta.version, record.version):
                continue
            updates.append(
                StoreUpdate(
                    ref=ref,
                    title=offered.title,
                    installed=record.version,
                    latest=offered.meta.version,
                    source=listing.url,
                    source_name=listing.name,
                    code=offered.code_folder is not None,
                )
            )
        return updates

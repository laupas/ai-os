from aios.renames.rename_kind import RenameKind
from aios.renames.rename_part import RenamePart
from aios.store.store_installs import StoreInstalls
from aios.store.store_kind import StoreKind
from aios.store.store_ref import StoreRef


class StoreReferences(RenamePart):
    """An item installed from the Store keeps its record, and with it its updates:
    the record moves to the new name and remembers the name the source offers it
    under."""

    def __init__(self, installs: StoreInstalls) -> None:
        self._installs = installs

    def uses(self, kind: RenameKind, old: str) -> list[str]:
        ref = StoreRef(kind=StoreKind(kind.value), id=old)
        return ["its Store record"] if self._installs.get(ref) else []

    async def apply(self, kind: RenameKind, old: str, new: str) -> None:
        if self.uses(kind, old):
            await self._installs.rename(
                StoreRef(kind=StoreKind(kind.value), id=old),
                StoreRef(kind=StoreKind(kind.value), id=new),
            )

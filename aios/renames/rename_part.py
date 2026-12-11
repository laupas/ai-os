from abc import ABC, abstractmethod

from aios.renames.rename_kind import RenameKind


class RenamePart(ABC):
    """One place that refers to things by name, kept right when one is renamed."""

    @abstractmethod
    def uses(self, kind: RenameKind, old: str) -> list[str]:
        """What here refers to `old`, in words: what the rename will change."""

    @abstractmethod
    async def apply(self, kind: RenameKind, old: str, new: str) -> None:
        """Changes what here refers to `old` to `new`."""

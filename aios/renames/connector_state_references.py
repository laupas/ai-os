import asyncio
import shutil
from pathlib import Path

from aios.renames.rename_kind import RenameKind
from aios.renames.rename_part import RenamePart


class ConnectorStateReferences(RenamePart):
    """A code connector keeps files of its own in a folder named after it."""

    def __init__(self, state_root: Path) -> None:
        self._root = Path(state_root)

    def uses(self, kind: RenameKind, old: str) -> list[str]:
        if kind is RenameKind.CONNECTOR and (self._root / old).is_dir():
            return ["its stored state"]
        return []

    async def apply(self, kind: RenameKind, old: str, new: str) -> None:
        if not self.uses(kind, old) or (self._root / new).exists():
            return
        await asyncio.to_thread(shutil.move, self._root / old, self._root / new)

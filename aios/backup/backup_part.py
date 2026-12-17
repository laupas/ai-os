from enum import StrEnum
from pathlib import PurePosixPath


class BackupPart(StrEnum):
    """One of the three folders a backup can hold (README, "Where the data is"): the
    configuration repository, the runtime state, and the storages' files. A backup
    holds any of them; a restore replaces only those it holds."""

    CONFIG = "config"
    DATA = "data"
    STORAGES = "storages"

    @classmethod
    def all(cls) -> list["BackupPart"]:
        return list(cls)

    @classmethod
    def of(cls, inside: PurePosixPath) -> "BackupPart":
        """The part an archive path (relative to `data/`) belongs to."""
        top = inside.parts[0] if inside.parts else ""
        if top == cls.CONFIG.value:
            return cls.CONFIG
        if top == cls.STORAGES.value:
            return cls.STORAGES
        return cls.DATA

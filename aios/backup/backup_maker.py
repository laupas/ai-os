import asyncio
from collections.abc import Collection
from importlib.metadata import version

from aios.backup.backup_archive import LEFT_OUT, LEFT_OUT_FILES, BackupArchive
from aios.backup.backup_cipher import BackupCipher
from aios.backup.backup_header import BackupHeader
from aios.backup.backup_part import BackupPart
from aios.common.clock import Clock


class BackupMaker:
    """A backup of the data dir, ready to download: archived, then sealed with the
    secrets key. Made while ai-os runs: each document is written whole (a temporary
    file, then a rename), so every file in it is complete, though a write during the
    backup may be in it or not."""

    def __init__(self, archive: BackupArchive, cipher: BackupCipher, clock: Clock) -> None:
        self._archive = archive
        self._cipher = cipher
        self._clock = clock

    async def make(self, parts: Collection[BackupPart] = tuple(BackupPart)) -> tuple[str, bytes]:
        """The file name and the backup of the parts asked for. A backup of some of
        them names them in the file name."""
        chosen = [part for part in BackupPart if part in parts]
        if not chosen:
            raise ValueError("a backup holds at least one of config, data and storages")
        archive = await asyncio.to_thread(self._archive.build, chosen)
        now = self._clock.now()
        header = BackupHeader(
            created_at=now,
            aios_version=version("aios"),
            key_fingerprint=self._cipher.fingerprint(),
            left_out=[*LEFT_OUT, *LEFT_OUT_FILES],
            parts=chosen,
        )
        sealed = await asyncio.to_thread(self._cipher.seal, header, archive)
        stamp = now.strftime("%Y-%m-%d-%H%M")
        key = self._cipher.fingerprint().replace(" ", "")
        some = "" if len(chosen) == len(BackupPart) else "-" + "-".join(chosen)
        return f"aios-backup-{stamp}{some}-{key}.aiosbackup", sealed

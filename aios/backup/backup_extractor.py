import io
import tarfile
from collections import Counter
from collections.abc import Collection, Iterator
from pathlib import Path, PurePosixPath

from aios.backup.backup_archive import BackupArchive
from aios.backup.backup_part import BackupPart
from aios.backup.backup_roots import BackupRoots
from aios.backup.backup_unreadable import BackupUnreadable

ROOT = "data"
# A backup of the data or the configuration has at least one of these, by the parts
# it holds; anything else is not a backup of ai-os. A backup of the storages alone
# may be empty.
EXPECTED = {BackupPart.DATA: "users", BackupPart.CONFIG: "config"}
ALL = tuple(BackupPart)


class BackupExtractor:
    """Checks a backup's archive and unpacks it into the data dir, and the
    configuration and storages into theirs when they have their own
    (`BackupRoots`). Every entry has to pass Python's `data` filter for the folder it
    lands in (no absolute paths, no `..`, no links leading out, no devices) and be
    something a backup holds at all (`BackupArchive`), within the parts its header
    names (`BackupPart`): a file crafted to write anywhere else, or into a folder the
    backup says it leaves alone, is refused before anything is touched."""

    def check(
        self, archive: bytes, roots: BackupRoots, parts: Collection[BackupPart] = ALL
    ) -> tuple[int, int, dict[str, int]]:
        """Files, unpacked bytes and files per top-level entry; raises
        `BackupUnreadable` for anything a backup of ai-os cannot hold."""
        files = size = 0
        folders: Counter[str] = Counter()
        with self._open(archive) as tar:
            entries = list(self._checked(tar, roots, parts))
        for top, _, member in entries:
            if member.isfile():
                files += 1
                size += member.size
                folders[top] += 1
        expected = [name for part, name in EXPECTED.items() if part in parts]
        if expected and not any(name in folders for name in expected):
            raise BackupUnreadable("this is not the data dir of ai-os")
        return files, size, dict(sorted(folders.items()))

    def extract(
        self, archive: bytes, roots: BackupRoots, parts: Collection[BackupPart] = ALL
    ) -> None:
        with self._open(archive) as tar:
            entries = list(self._checked(tar, roots, parts))  # all checked before any is written
            by_root: dict[Path, list[tarfile.TarInfo]] = {}
            for _, root, member in entries:
                by_root.setdefault(root, []).append(member)
            for root, members in by_root.items():
                root.mkdir(parents=True, exist_ok=True)
                tar.extractall(root, members=members, filter="data")

    @staticmethod
    def _checked(
        tar: tarfile.TarFile, roots: BackupRoots, parts: Collection[BackupPart]
    ) -> Iterator[tuple[str, Path, tarfile.TarInfo]]:
        """Each entry as its top-level name, the folder it lands in, and itself
        renamed from `data/<path>` to the path in that folder, once it passed."""
        for member in tar.getmembers():
            name = PurePosixPath(member.name)
            if name == PurePosixPath(ROOT):
                continue
            if not name.parts or name.parts[0] != ROOT:
                raise BackupUnreadable(f"an entry outside the data dir: {member.name}")
            inside = name.relative_to(ROOT)
            if not BackupArchive.belongs(inside):
                raise BackupUnreadable(f"an entry a backup never holds: {inside}")
            if BackupPart.of(inside) not in parts:
                raise BackupUnreadable(f"an entry of a part the backup does not hold: {inside}")
            root, relative = roots.root_of(inside)
            if not relative.parts:
                continue  # the root itself, there already
            renamed = member.replace(name=str(relative), deep=False)
            try:
                yield inside.parts[0], root, tarfile.data_filter(renamed, str(root))
            except tarfile.FilterError as exc:
                raise BackupUnreadable(f"an unsafe entry: {member.name} ({exc})") from exc

    @staticmethod
    def _open(archive: bytes) -> tarfile.TarFile:
        try:
            return tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz")
        except (tarfile.TarError, OSError, EOFError) as exc:
            raise BackupUnreadable("the backup's archive is damaged") from exc

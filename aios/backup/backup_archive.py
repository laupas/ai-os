import io
import tarfile
from collections.abc import Callable, Collection
from pathlib import PurePosixPath

from aios.backup.backup_part import BackupPart
from aios.backup.backup_roots import BackupRoots

# Left out, relative to the data dir: what can be lost (logs), what must not travel
# (signed-in browsers, decrypted files, an older ai-os's key file), the Claude
# CLI's transcripts, sessions and own backups (large, and only for resuming a turn),
# downloaded transcription, image and embedding models (large, downloaded again),
# and the knowledge collections' indexes (`LEFT_OUT_FILES`, made again from their
# uploads and sources after a restore).
LEFT_OUT = (
    "logs",
    "models",
    "web-sessions",
    "variable-files",
    "secrets.key",
    "claude/projects",
    "claude/sessions",
    "claude/backups",
)
# Left out by pattern, relative to the data dir (`*` stands for one folder name).
LEFT_OUT_FILES = ("knowledge/*/index.sqlite", "knowledge/*/index.sqlite-journal")
# Never worth keeping, wherever they are: half-written files and macOS litter.
JUNK_PREFIXES = (".tmp-",)
JUNK_NAMES = (".DS_Store",)
# A restore's own working files at the top (`PendingRestore`, `RestoreOnStart`): a
# backup waiting to be applied, and the data a restore replaced.
RESTORE_ENTRIES = (".restore",)
RESTORE_PREFIXES = (".before-restore-",)


class _NoLinks(dict):
    """An inode table that remembers nothing, so `tarfile` never writes a hard link."""

    def __setitem__(self, key: object, value: object) -> None:
        return None


class BackupArchive:
    """The data dir as a gzip'd tar, without `LEFT_OUT` and `LEFT_OUT_FILES`. A
    configuration or storage root of its own (`BackupRoots.apart`) goes in under
    `data/config` or `data/storages`, where it would be in a single data dir. Only
    the parts asked for (`BackupPart`) go in. Symbolic links are kept as links, never
    followed, so nothing outside the roots comes along."""

    def __init__(self, roots: BackupRoots) -> None:
        self._roots = roots

    def build(self, parts: Collection[BackupPart] = tuple(BackupPart)) -> bytes:
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
            # Every file whole: tarfile would write a second name of one file (a hard
            # link) as a link, which the filter below has to leave out, and a
            # restore would lose it.
            tar.inodes = _NoLinks()  # type: ignore[assignment]
            apart = self._roots.apart()
            wanted = frozenset(parts)
            tar.add(
                self._roots.data,
                arcname="data",
                recursive=True,
                filter=self._keeper(apart, wanted),
            )
            for name, root in apart.items():
                if BackupPart(name) in wanted and root.is_dir():
                    tar.add(
                        root,
                        arcname=f"data/{name}",
                        recursive=True,
                        filter=self._keeper((), wanted),
                    )
        return buffer.getvalue()

    @staticmethod
    def belongs(inside: PurePosixPath) -> bool:
        """Whether a path, relative to the data dir, is something a backup holds: the
        same rule for making one and for checking one before a restore."""
        if any(inside == PurePosixPath(p) or PurePosixPath(p) in inside.parents for p in LEFT_OUT):
            return False
        if any(
            len(inside.parts) == len(PurePosixPath(p).parts) and inside.match(p)
            for p in LEFT_OUT_FILES
        ):
            return False
        top = inside.parts[0] if inside.parts else ""
        if top in RESTORE_ENTRIES:
            return False
        # A restore's data aside is at the top of each root: `data/.before-restore-…`,
        # and `data/config/.before-restore-…` for a configuration root of its own.
        if any(part.startswith(RESTORE_PREFIXES) for part in inside.parts[:2]):
            return False
        return not (inside.name in JUNK_NAMES or inside.name.startswith(JUNK_PREFIXES))

    @staticmethod
    def _keeper(
        apart: Collection[str], wanted: Collection[BackupPart]
    ) -> Callable[[tarfile.TarInfo], tarfile.TarInfo | None]:
        """The filter for one root; `apart` names the data dir's entries whose root is
        elsewhere, left out so a stale copy there cannot shadow the real one, and
        `wanted` the parts the backup holds."""

        def keep(info: tarfile.TarInfo) -> tarfile.TarInfo | None:
            path = PurePosixPath(info.name)
            inside = path.relative_to("data") if path != PurePosixPath("data") else PurePosixPath()
            if inside.parts and (inside.parts[0] in apart or BackupPart.of(inside) not in wanted):
                return None
            return BackupArchive._keep(info, inside)

        return keep

    @staticmethod
    def _keep(info: tarfile.TarInfo, inside: PurePosixPath) -> tarfile.TarInfo | None:
        if inside.parts and not BackupArchive.belongs(inside):
            return None
        if not (info.isfile() or info.isdir() or info.issym()):
            return None  # no sockets, devices or pipes
        info.uid = info.gid = 0
        info.uname = info.gname = ""
        return info

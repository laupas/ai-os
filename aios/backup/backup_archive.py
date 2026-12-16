import io
import tarfile
from pathlib import Path, PurePosixPath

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
    """The data dir as a gzip'd tar, without `LEFT_OUT` and `LEFT_OUT_FILES`.
    Symbolic links are kept as links, never followed, so nothing outside the data
    dir comes along."""

    def __init__(self, data_dir: Path) -> None:
        self._root = Path(data_dir)

    def build(self) -> bytes:
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
            # Every file whole: tarfile would write a second name of one file (a hard
            # link) as a link, which the filter below has to leave out, and a
            # restore would lose it.
            tar.inodes = _NoLinks()  # type: ignore[assignment]
            tar.add(self._root, arcname="data", recursive=True, filter=self._keep)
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
        if top in RESTORE_ENTRIES or top.startswith(RESTORE_PREFIXES):
            return False
        return not (inside.name in JUNK_NAMES or inside.name.startswith(JUNK_PREFIXES))

    @staticmethod
    def _keep(info: tarfile.TarInfo) -> tarfile.TarInfo | None:
        path = PurePosixPath(info.name)
        inside = path.relative_to("data") if path != PurePosixPath("data") else PurePosixPath()
        if inside.parts and not BackupArchive.belongs(inside):
            return None
        if not (info.isfile() or info.isdir() or info.issym()):
            return None  # no sockets, devices or pipes
        info.uid = info.gid = 0
        info.uname = info.gname = ""
        return info

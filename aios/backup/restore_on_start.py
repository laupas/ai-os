import logging
import shutil
from pathlib import Path, PurePosixPath

from aios.backup.backup_cipher import BackupCipher
from aios.backup.backup_extractor import BackupExtractor
from aios.backup.backup_part import BackupPart
from aios.backup.backup_roots import BackupRoots
from aios.backup.backup_unreadable import BackupUnreadable
from aios.backup.pending_restore import FOLDER, PendingRestore
from aios.backup.restore_record import RestoreRecord
from aios.common.clock import Clock

log = logging.getLogger(__name__)

# What a restore leaves where it is: what a backup does not hold and must not lose
# (the logs, the Claude CLI's transcripts, an older ai-os's key file), and its own files.
KEPT = ("logs", "secrets.key", FOLDER)
KEPT_IN_CLAUDE = ("projects", "sessions", "backups")
ASIDE = ".before-restore-"


class RestoreOnStart:
    """Applies a confirmed restore at start, before anything reads the data dir: the
    data in place moves into `<data>/.before-restore-<time>/` (and a configuration or
    storage root of its own into `<root>/.before-restore-<time>/`, on its own disk),
    the backup is unpacked in its stead. Only the parts the backup holds
    (`BackupContents.parts`) are replaced; the others stay as they are. If unpacking
    fails, what was unpacked is
    removed and the data moves back; the start then goes on with it. Run from
    `__main__`, ahead of everything.

    Secrets in a backup made with a previous key are moved onto the key in use by
    `SecretsKeyRotation`, a little later in the same start."""

    def __init__(
        self,
        roots: BackupRoots,
        pending: PendingRestore,
        cipher: BackupCipher,
        extractor: BackupExtractor,
        clock: Clock,
    ) -> None:
        self._roots = roots
        self._pending = pending
        self._cipher = cipher
        self._extractor = extractor
        self._clock = clock

    def run(self) -> None:
        if not self._pending.confirmed():
            return
        contents = self._pending.pending()
        assert contents is not None
        parts = frozenset(contents.parts)
        try:
            archive = self._cipher.open(self._pending.blob())
            self._extractor.check(archive, self._roots, parts)
        except (BackupUnreadable, OSError) as exc:
            log.error("the backup cannot be restored, nothing changed: %s", exc)
            self._pending.fail(str(exc))
            return
        now = self._clock.now()
        name = f"{ASIDE}{now.strftime('%Y-%m-%d-%H%M%S')}"
        moved = {root: self._move_aside(root, root / name, parts) for root in self._all(parts)}
        try:
            self._extractor.extract(archive, self._roots, parts)
        except Exception as exc:
            log.exception("restoring failed; putting the data back")
            for root, entries in moved.items():
                self._clear_restored(root, parts)
                self._move_back(root, root / name, entries)
            self._pending.fail(f"unpacking failed, the data was put back: {exc}")
            return
        self._pending.finish(RestoreRecord(restored_at=now, backup=contents, kept_in=name))
        log.warning(
            "restored the backup of %s (key %s); the data it replaced is in %s",
            contents.created_at.isoformat(),
            contents.key_fingerprint,
            ", ".join(str(root / name) for root in moved),
        )

    def _all(self, parts: frozenset[BackupPart]) -> list[Path]:
        """The data dir, then each root of its own that the backup replaces."""
        apart = self._roots.apart()
        return [Path(self._roots.data), *(r for n, r in apart.items() if BackupPart(n) in parts)]

    def _movable(self, root: Path, parts: frozenset[BackupPart]) -> list[Path]:
        """Entries of a root to move aside, relative to it. In the data dir, the
        entries kept where they are (`KEPT`), those of a root of its own, and those
        of a part the backup does not hold stay."""
        if not root.is_dir():
            return []
        data = root == Path(self._roots.data)
        apart = self._roots.apart() if data else {}
        entries: list[Path] = []
        for entry in sorted(root.iterdir()):
            if entry.name.startswith(ASIDE):
                continue
            if data and (entry.name in KEPT or entry.name in apart):
                continue
            if data and BackupPart.of(PurePosixPath(entry.name)) not in parts:
                continue
            if data and entry.name == "claude" and entry.is_dir():
                entries += [
                    Path("claude") / child.name
                    for child in sorted(entry.iterdir())
                    if child.name not in KEPT_IN_CLAUDE
                ]
                continue
            entries.append(Path(entry.name))
        return entries

    def _move_aside(self, root: Path, aside: Path, parts: frozenset[BackupPart]) -> list[Path]:
        moved = self._movable(root, parts)
        for relative in moved:
            target = aside / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(root / relative, target)
        return moved

    def _clear_restored(self, root: Path, parts: frozenset[BackupPart]) -> None:
        for relative in self._movable(root, parts):
            path = root / relative
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path)
            else:
                path.unlink(missing_ok=True)

    def _move_back(self, root: Path, aside: Path, moved: list[Path]) -> None:
        for relative in moved:
            (root / relative).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(aside / relative, root / relative)
        shutil.rmtree(aside, ignore_errors=True)

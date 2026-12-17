import io
import tarfile

from aios.backup.backup_archive import BackupArchive
from aios.backup.backup_cipher import BackupCipher
from aios.backup.backup_contents import BackupContents
from aios.backup.backup_extractor import BackupExtractor
from aios.backup.backup_maker import BackupMaker
from aios.backup.backup_roots import BackupRoots
from aios.backup.pending_restore import PendingRestore
from aios.backup.restore_on_start import RestoreOnStart
from aios.variables.secret_box import SecretBox
from tests.fakes.fake_clock import FakeClock

KEY = "a test key, long enough for one"


def _write(root, files):  # type: ignore[no-untyped-def]
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)


def _read(root):  # type: ignore[no-untyped-def]
    return {
        str(p.relative_to(root)): p.read_text()
        for p in sorted(root.rglob("*"))
        if p.is_file() and not str(p.relative_to(root)).startswith((".restore", ".before-restore-"))
    }


def _split(base) -> BackupRoots:  # type: ignore[no-untyped-def]
    return BackupRoots(base / "data", base / "config", base / "storages")


def _names(archive: bytes) -> set[str]:
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        return {m.name for m in tar.getmembers() if m.isfile()}


def test_roots_of_their_own_go_into_the_archive_where_they_would_be_in_one_data_dir(
    tmp_path,
) -> None:
    roots = _split(tmp_path)
    _write(roots.data, {"users/alice.json": "Alice", "config/aios.yaml": "stale copy"})
    _write(roots.config, {"aios.yaml": "channels: [web]", ".before-restore-x/old.yaml": "old"})
    _write(roots.storages, {"qms/files/SOP.md": "# SOP"})
    archive = BackupArchive(roots).build()
    assert _names(archive) == {
        "data/users/alice.json",
        "data/config/aios.yaml",
        "data/storages/qms/files/SOP.md",
    }
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        config = tar.extractfile("data/config/aios.yaml")
        assert config is not None and config.read() == b"channels: [web]"  # not the stale one
    files, _, folders = BackupExtractor().check(archive, roots)
    assert files == 3 and folders == {"config": 1, "storages": 1, "users": 1}


def test_a_backup_of_one_data_dir_restores_into_roots_of_their_own(tmp_path) -> None:
    then = tmp_path / "then"
    _write(then, {"users/a.json": "A", "config/aios.yaml": "y", "storages/s/files/f.md": "f"})
    archive = BackupArchive(BackupRoots.single(then)).build()
    roots = _split(tmp_path / "now")
    BackupExtractor().extract(archive, roots)
    assert _read(roots.data) == {"users/a.json": "A"}
    assert _read(roots.config) == {"aios.yaml": "y"}
    assert _read(roots.storages) == {"s/files/f.md": "f"}
    # And back: a backup of the split layout restores into one data dir.
    single = tmp_path / "single"
    BackupExtractor().extract(BackupArchive(roots).build(), BackupRoots.single(single))
    assert _read(single) == {
        "users/a.json": "A",
        "config/aios.yaml": "y",
        "storages/s/files/f.md": "f",
    }


async def _confirmed(tmp_path, roots: BackupRoots):  # type: ignore[no-untyped-def]
    then = tmp_path / "then"
    _write(then, {"users/a.json": "A then", "config/aios.yaml": "then", "storages/s/f.md": "then"})
    cipher = BackupCipher(SecretBox(KEY))
    _, blob = await BackupMaker(BackupArchive(BackupRoots.single(then)), cipher, FakeClock()).make()
    header = BackupCipher.header(blob)
    pending = PendingRestore(roots.data)
    pending.stage(
        blob,
        BackupContents(
            created_at=header.created_at,
            aios_version=header.aios_version,
            key_fingerprint=header.key_fingerprint,
            files=3,
            size=1,
            folders={},
        ),
    )
    pending.confirm()
    return pending, cipher


async def test_a_restore_replaces_every_root_and_keeps_the_old_beside_each(tmp_path) -> None:
    roots = _split(tmp_path / "now")
    _write(roots.data, {"users/a.json": "A now", "logs/aios.log": "kept"})
    _write(roots.config, {"aios.yaml": "now"})
    _write(roots.storages, {"s/f.md": "now"})
    pending, cipher = await _confirmed(tmp_path, roots)
    RestoreOnStart(roots, pending, cipher, BackupExtractor(), FakeClock()).run()
    assert _read(roots.data) == {"users/a.json": "A then", "logs/aios.log": "kept"}
    assert _read(roots.config) == {"aios.yaml": "then"}
    assert _read(roots.storages) == {"s/f.md": "then"}
    kept = pending.last()
    assert kept is not None
    assert (roots.config / kept.kept_in / "aios.yaml").read_text() == "now"
    assert (roots.storages / kept.kept_in / "s" / "f.md").read_text() == "now"


async def test_a_failed_restore_puts_every_root_back(tmp_path) -> None:
    roots = _split(tmp_path / "now")
    _write(roots.data, {"users/a.json": "A now"})
    _write(roots.config, {"aios.yaml": "now"})
    _write(roots.storages, {"s/f.md": "now"})
    pending, cipher = await _confirmed(tmp_path, roots)

    class Broken(BackupExtractor):
        def extract(self, archive, roots, parts=()):  # type: ignore[no-untyped-def]
            (roots.config / "half.yaml").write_text("half")
            raise OSError("disk full")

    RestoreOnStart(roots, pending, cipher, Broken(), FakeClock()).run()
    assert _read(roots.data) == {"users/a.json": "A now"}
    assert _read(roots.config) == {"aios.yaml": "now"}
    assert _read(roots.storages) == {"s/f.md": "now"}
    assert pending.failure()

import io
import tarfile

import pytest

from aios.backup.backup_archive import BackupArchive
from aios.backup.backup_cipher import BackupCipher
from aios.backup.backup_contents import BackupContents
from aios.backup.backup_extractor import BackupExtractor
from aios.backup.backup_maker import BackupMaker
from aios.backup.backup_part import BackupPart
from aios.backup.backup_roots import BackupRoots
from aios.backup.backup_unreadable import BackupUnreadable
from aios.backup.pending_restore import PendingRestore
from aios.backup.restore_on_start import RestoreOnStart
from aios.variables.secret_box import SecretBox
from tests.fakes.fake_clock import FakeClock

KEY = "a test key, long enough for one"
CONFIG, DATA, STORAGES = BackupPart.CONFIG, BackupPart.DATA, BackupPart.STORAGES


def _write(root, files):  # type: ignore[no-untyped-def]
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)


def _read(root):  # type: ignore[no-untyped-def]
    return {
        str(p.relative_to(root)): p.read_text()
        for p in sorted(root.rglob("*"))
        if p.is_file()
        and ".restore" not in p.parts[len(root.parts) :][:1]
        and not any(part.startswith(".before-restore-") for part in p.parts)
    }


def _names(archive: bytes) -> set[str]:
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        return {m.name for m in tar.getmembers() if m.isfile()}


def _split(base) -> BackupRoots:  # type: ignore[no-untyped-def]
    return BackupRoots(base / "data", base / "config", base / "storages")


EVERYTHING = {"users/a.json": "A", "config/aios.yaml": "y", "storages/s/f.md": "f"}


@pytest.mark.parametrize(
    ("parts", "names"),
    [
        ([CONFIG], {"data/config/aios.yaml"}),
        ([DATA], {"data/users/a.json"}),
        ([STORAGES], {"data/storages/s/f.md"}),
        ([CONFIG, STORAGES], {"data/config/aios.yaml", "data/storages/s/f.md"}),
    ],
)
def test_a_backup_holds_only_the_parts_asked_for_in_either_layout(tmp_path, parts, names) -> None:
    single = tmp_path / "single"
    _write(single, EVERYTHING)
    assert _names(BackupArchive(BackupRoots.single(single)).build(parts)) == names
    split = _split(tmp_path / "split")
    _write(split.data, {"users/a.json": "A"})
    _write(split.config, {"aios.yaml": "y"})
    _write(split.storages, {"s/f.md": "f"})
    assert _names(BackupArchive(split).build(parts)) == names


async def test_the_header_and_the_file_name_say_which_parts(tmp_path) -> None:
    _write(tmp_path, EVERYTHING)
    cipher = BackupCipher(SecretBox(KEY))
    maker = BackupMaker(BackupArchive(BackupRoots.single(tmp_path)), cipher, FakeClock())
    name, blob = await maker.make([STORAGES, CONFIG])
    assert "-config-storages-" in name
    assert BackupCipher.header(blob).parts == [CONFIG, STORAGES]
    name, blob = await maker.make()
    assert "-config-" not in name and BackupCipher.header(blob).parts == BackupPart.all()
    with pytest.raises(ValueError):
        await maker.make([])


def test_an_entry_of_a_part_the_header_leaves_out_is_refused(tmp_path) -> None:
    then = tmp_path / "then"
    _write(then, EVERYTHING)
    archive = BackupArchive(BackupRoots.single(then)).build()
    now = tmp_path / "now"
    with pytest.raises(BackupUnreadable, match="does not hold"):
        BackupExtractor().check(archive, BackupRoots.single(now), [CONFIG])
    with pytest.raises(BackupUnreadable):
        BackupExtractor().extract(archive, BackupRoots.single(now), [CONFIG])
    assert not now.exists()


def test_a_backup_of_the_storages_alone_may_be_empty(tmp_path) -> None:
    (tmp_path / "then").mkdir()
    archive = BackupArchive(BackupRoots.single(tmp_path / "then")).build([STORAGES])
    assert (
        BackupExtractor().check(archive, BackupRoots.single(tmp_path / "now"), [STORAGES])[0] == 0
    )


async def _restore(tmp_path, roots: BackupRoots, parts) -> PendingRestore:  # type: ignore[no-untyped-def]
    then = tmp_path / "then"
    _write(then, {"users/a.json": "A then", "config/aios.yaml": "then", "storages/s/f.md": "then"})
    cipher = BackupCipher(SecretBox(KEY))
    maker = BackupMaker(BackupArchive(BackupRoots.single(then)), cipher, FakeClock())
    _, blob = await maker.make(parts)
    header = BackupCipher.header(blob)
    files, size, folders = BackupExtractor().check(cipher.open(blob), roots, header.parts)
    pending = PendingRestore(roots.data)
    pending.stage(
        blob,
        BackupContents(
            created_at=header.created_at,
            aios_version=header.aios_version,
            key_fingerprint=header.key_fingerprint,
            files=files,
            size=size,
            folders=folders,
            parts=header.parts,
        ),
    )
    pending.confirm()
    RestoreOnStart(roots, pending, cipher, BackupExtractor(), FakeClock()).run()
    assert pending.failure() is None
    return pending


async def test_restoring_the_configuration_alone_leaves_the_rest_as_it_is(tmp_path) -> None:
    roots = _split(tmp_path / "now")
    _write(roots.data, {"users/a.json": "A now", "users/b.json": "B now"})
    _write(roots.config, {"aios.yaml": "now", "agents/new.md": "added since"})
    _write(roots.storages, {"s/f.md": "now"})
    pending = await _restore(tmp_path, roots, [CONFIG])
    assert _read(roots.config) == {"aios.yaml": "then"}
    assert _read(roots.data) == {"users/a.json": "A now", "users/b.json": "B now"}
    assert _read(roots.storages) == {"s/f.md": "now"}
    assert not list(roots.storages.glob(".before-restore-*"))
    kept = pending.last()
    assert kept is not None and kept.backup.parts == [CONFIG]
    assert (roots.config / kept.kept_in / "agents" / "new.md").read_text() == "added since"


async def test_restoring_the_data_alone_in_one_data_dir_keeps_config_and_storages(tmp_path) -> None:
    data = tmp_path / "now"
    _write(data, {"users/a.json": "A now", "config/aios.yaml": "now", "storages/s/f.md": "now"})
    pending = await _restore(tmp_path, BackupRoots.single(data), [DATA])
    assert _read(data) == {
        "users/a.json": "A then",
        "config/aios.yaml": "now",
        "storages/s/f.md": "now",
    }
    kept = pending.last()
    assert kept is not None and not (data / kept.kept_in / "config").exists()


def test_a_backup_made_before_the_choice_holds_all_three() -> None:
    contents = BackupContents.model_validate_json(
        '{"created_at": "2026-12-01T00:00:00Z", "aios_version": "2.44.0",'
        ' "key_fingerprint": "ab", "files": 1, "size": 1, "folders": {}}'
    )
    assert contents.parts == [CONFIG, DATA, STORAGES]

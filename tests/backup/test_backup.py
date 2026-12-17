import io
import os
import tarfile

import pytest

from aios.backup.backup_archive import LEFT_OUT, LEFT_OUT_FILES, BackupArchive
from aios.backup.backup_cipher import BackupCipher
from aios.backup.backup_maker import BackupMaker
from aios.backup.backup_roots import BackupRoots
from aios.backup.backup_unreadable import BackupUnreadable
from aios.variables.secret_box import SecretBox
from tests.fakes.fake_clock import FakeClock


def _data_dir(tmp_path):  # type: ignore[no-untyped-def]
    data = tmp_path / "data"
    files = {
        "users/alice.json": '{"name": "Alice Example"}',
        "config/aios.yaml": "channels: [web]\n",
        "config/.git/HEAD": "ref: refs/heads/dev\n",
        "claude/.claude.json": "{}",
        "logs/aios.log": "a line",
        "web-sessions/abc.json": "{}",
        "variable-files/GMAIL_KEYS": "decrypted",
        "secrets.key": "an older key",
        "claude/projects/p/turn.jsonl": "a transcript",
        "claude/sessions/s.json": "{}",
        "claude/backups/c.json": "{}",
        "users/.tmp-123.json": "half",
        ".DS_Store": "litter",
    }
    for name, text in files.items():
        (data / name).parent.mkdir(parents=True, exist_ok=True)
        (data / name).write_text(text)
    os.symlink(tmp_path / "outside.txt", data / "config" / "skills-link")
    (tmp_path / "outside.txt").write_text("not ours")
    return data


def _names(archive: bytes) -> dict[str, tarfile.TarInfo]:
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        return {m.name: m for m in tar.getmembers()}


async def test_a_backup_holds_the_data_dir_without_what_must_not_travel(tmp_path) -> None:
    box = SecretBox("a test key, long enough for one")
    cipher = BackupCipher(box)
    name, blob = await BackupMaker(
        BackupArchive(BackupRoots.single(_data_dir(tmp_path))), cipher, FakeClock()
    ).make()

    assert name.startswith("aios-backup-") and name.endswith(".aiosbackup")
    assert box.fingerprint().replace(" ", "") in name
    header = BackupCipher.header(blob)
    assert header.key_fingerprint == box.fingerprint() and header.left_out == [
        *LEFT_OUT,
        *LEFT_OUT_FILES,
    ]
    assert b"Alice Example" not in blob  # sealed

    members = _names(cipher.open(blob))
    assert {"data/users/alice.json", "data/config/aios.yaml", "data/config/.git/HEAD"} <= set(
        members
    )
    assert "data/claude/.claude.json" in members  # the CLI's sign-ins come along
    for gone in (
        "logs",
        "web-sessions",
        "variable-files",
        "secrets.key",
        "claude/projects",
        "claude/sessions",
        "claude/backups",
        "users/.tmp-123.json",
        ".DS_Store",
    ):
        assert not any(m == f"data/{gone}" or m.startswith(f"data/{gone}/") for m in members)
    link = members["data/config/skills-link"]
    assert link.issym() and link.uid == 0 and link.uname == ""  # a link, never what it points at


async def test_only_the_same_key_opens_a_backup_and_nothing_can_be_altered(tmp_path) -> None:
    data = _data_dir(tmp_path)
    sealed = BackupCipher(SecretBox("a test key, long enough for one"))
    _, blob = await BackupMaker(BackupArchive(BackupRoots.single(data)), sealed, FakeClock()).make()

    other = BackupCipher(SecretBox("another key, long enough as well"))
    with pytest.raises(BackupUnreadable) as caught:
        other.open(blob)
    assert sealed.fingerprint() in str(caught.value) and other.fingerprint() in str(caught.value)

    forged = blob.replace(b'"format":1', b'"format":2', 1)
    assert forged != blob
    with pytest.raises(BackupUnreadable):
        sealed.open(forged)  # the header is bound to the contents
    with pytest.raises(BackupUnreadable):
        sealed.open(b"PK\x03\x04 a zip file")
    with pytest.raises(BackupUnreadable):
        sealed.open(blob[:60])


def test_a_hard_linked_file_is_kept_whole_under_each_name(tmp_path) -> None:
    data = tmp_path / "data"
    (data / "claude").mkdir(parents=True)
    (data / "claude" / "a.json").write_text("same")
    os.link(data / "claude" / "a.json", data / "claude" / "b.json")
    with tarfile.open(
        fileobj=io.BytesIO(BackupArchive(BackupRoots.single(data)).build()), mode="r:gz"
    ) as tar:
        files = {m.name: m for m in tar.getmembers() if m.name.startswith("data/claude/")}
        assert set(files) == {"data/claude/a.json", "data/claude/b.json"}
        assert all(m.isfile() for m in files.values())
        assert tar.extractfile(files["data/claude/b.json"]).read() == b"same"  # type: ignore[union-attr]


def test_a_knowledge_index_is_left_out_and_the_storages_files_come_along(tmp_path) -> None:
    data = tmp_path / "data"
    files = data / "storages" / "sops" / "files"
    files.mkdir(parents=True)
    (files / "SOP.pdf").write_bytes(b"%PDF-1.4")
    (files / "index.sqlite").write_bytes(b"a file that happens to be called so")
    versions = data / "storages" / "sops" / ".aios" / "versions" / "SOP.pdf"
    versions.mkdir(parents=True)
    (versions / "20261216T120000000000Z.pdf").write_bytes(b"%PDF-1.3")
    (data / "knowledge" / "sops").mkdir(parents=True)
    (data / "knowledge" / "sops" / "index.sqlite").write_bytes(b"SQLite format 3")
    (data / "knowledge" / "sops" / "status.json").write_text("{}")
    members = set(_names(BackupArchive(BackupRoots.single(data)).build()))
    assert "data/storages/sops/files/SOP.pdf" in members
    assert "data/storages/sops/files/index.sqlite" in members
    assert "data/storages/sops/.aios/versions/SOP.pdf/20261216T120000000000Z.pdf" in members
    assert "data/knowledge/sops/status.json" in members
    assert "data/knowledge/sops/index.sqlite" not in members

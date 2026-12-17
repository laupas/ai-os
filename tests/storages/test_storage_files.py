import os

import pytest

from aios.storages.storage_author import StorageAuthor
from aios.storages.storage_file_error import StorageFileError
from aios.storages.storage_listener import StorageListener
from aios.storages.storage_path import StoragePath
from tests.fakes.open_audience import OpenAudience
from tests.fakes.world import World
from tests.storages.storage_world import StorageWorld

ALICE = StorageAuthor(user_id="alice")


class Recorder(StorageListener):
    def __init__(self) -> None:
        self.changes: list[str] = []

    def changed(self, storage: str) -> None:
        self.changes.append(storage)


async def storages(tmp_path) -> tuple[World, StorageWorld]:
    w = World()
    s = StorageWorld(tmp_path / "data", w.store, w.conversations, OpenAudience(), w.clock)
    await s.storage("docs")
    return w, s


def test_a_path_is_safe_segments_or_refused() -> None:
    assert StoragePath.of("/reports//2026 review.md/") == "reports/2026 review.md"
    assert StoragePath.of("", root_allowed=True) == ""
    for bad in ("../escape.md", "a/../../b", ".hidden", "a/.git/x", "x\n.md", "/".join("a" * 10)):
        with pytest.raises(StorageFileError):
            StoragePath.of(bad)
    with pytest.raises(StorageFileError):
        StoragePath.of("")


async def test_a_file_is_saved_listed_read_and_recorded(tmp_path) -> None:
    _, s = await storages(tmp_path)
    recorder = Recorder()
    s.listeners.append(recorder)
    entry = await s.files.write(
        "docs",
        "reports/review.md",
        b"# Review",
        StorageAuthor(user_id="bob", conversation_id="c1", ai_generated=True),
    )
    assert (entry.path, entry.size, entry.ai_generated, entry.updated_by) == (
        "reports/review.md",
        8,
        True,
        "bob",
    )
    top = await s.files.list("docs")
    assert [(e.path, e.folder) for e in top] == [("reports", True)]
    inside = await s.files.list("docs", "reports")
    assert [e.name for e in inside] == ["review.md"]
    assert await s.files.read("docs", "reports/review.md") == b"# Review"
    assert recorder.changes == ["docs"]
    # What ai-os keeps about the files is not one of them.
    assert all(".aios" not in e.path for e in await s.files.list("docs", recursive=True))


async def test_saving_over_a_file_keeps_versions_up_to_the_limit(tmp_path) -> None:
    _, s = await storages(tmp_path)
    s.config = s.config.model_copy(update={"versions": 2})
    for text in (b"one", b"two", b"three", b"four"):
        await s.files.write("docs", "a.txt", text, ALICE)
    versions = await s.files.versions("docs", "a.txt")
    assert [await s.files.read_version("docs", "a.txt", v.id) for v in versions] == [
        b"three",
        b"two",
    ]
    restored = await s.files.restore("docs", "a.txt", versions[1].id, ALICE)
    assert restored.size == 3
    assert await s.files.read("docs", "a.txt") == b"two"
    newest = (await s.files.versions("docs", "a.txt"))[0]
    assert await s.files.read_version("docs", "a.txt", newest.id) == b"four"


async def test_a_deleted_file_is_kept_as_a_version_and_a_folder_must_be_empty(tmp_path) -> None:
    _, s = await storages(tmp_path)
    await s.files.write("docs", "old/a.txt", b"keep me", ALICE)
    with pytest.raises(StorageFileError, match="not empty"):
        await s.files.delete("docs", "old")
    await s.files.delete("docs", "old/a.txt")
    assert await s.files.entry("docs", "old/a.txt") is None
    versions = await s.files.versions("docs", "old/a.txt")
    assert await s.files.read_version("docs", "old/a.txt", versions[0].id) == b"keep me"
    await s.files.delete("docs", "old")
    assert await s.files.list("docs") == []


async def test_moving_takes_metadata_and_versions_along(tmp_path) -> None:
    _, s = await storages(tmp_path)
    await s.files.write("docs", "a.md", b"one", StorageAuthor(user_id="bob", ai_generated=True))
    await s.files.write("docs", "a.md", b"two", StorageAuthor(user_id="bob", ai_generated=True))
    moved = await s.files.move("docs", "a.md", "archive/b.md")
    assert moved.ai_generated and moved.updated_by == "bob"
    assert len(await s.files.versions("docs", "archive/b.md")) == 1
    with pytest.raises(StorageFileError):
        await s.files.move("docs", "archive", "archive/inside")
    await s.files.write("docs", "c.md", b"x", ALICE)
    with pytest.raises(StorageFileError, match="exists"):
        await s.files.move("docs", "c.md", "archive/b.md")


async def test_limits_hold_per_file_and_per_storage(tmp_path) -> None:
    _, s = await storages(tmp_path)
    s.config = s.config.model_copy(update={"max_file_mb": 1})
    with pytest.raises(StorageFileError, match="larger than 1 MB"):
        await s.files.write("docs", "big.bin", b"x" * (1024**2 + 1), ALICE)
    await s.storage("small", max_mb=1)
    await s.files.write("small", "a.bin", b"x" * (700 * 1024), ALICE)
    with pytest.raises(StorageFileError, match="more than 1 MB"):
        await s.files.write("small", "b.bin", b"x" * (400 * 1024), ALICE)
    # Replacing a file counts only the difference.
    await s.files.write("small", "a.bin", b"x" * (900 * 1024), ALICE)


async def test_nothing_leaves_the_storage(tmp_path) -> None:
    _, s = await storages(tmp_path)
    outside = tmp_path / "secret.txt"
    outside.write_text("secret")
    s.put("docs", "ok.txt", "fine")
    os.symlink(outside, s.paths.files("docs") / "leak.txt")
    os.symlink(tmp_path, s.paths.files("docs") / "folder", target_is_directory=True)
    with pytest.raises(StorageFileError, match="link"):
        await s.files.read("docs", "leak.txt")
    with pytest.raises(StorageFileError, match="link"):
        await s.files.write("docs", "folder/x.txt", b"x", ALICE)
    assert [e.name for e in await s.files.list("docs")] == ["ok.txt"]
    with pytest.raises(StorageFileError, match="no storage"):
        await s.files.list("nope")


async def test_a_file_put_there_on_the_host_is_listed_without_metadata(tmp_path) -> None:
    _, s = await storages(tmp_path)
    await s.files.write("docs", "a.md", b"one", StorageAuthor(user_id="bob", ai_generated=True))
    s.put("docs", "a.md", "changed on the host")
    entry = await s.files.entry("docs", "a.md")
    assert entry is not None and not entry.ai_generated and entry.updated_by is None


async def test_a_reader_gives_text_of_documents_and_refuses_the_rest(tmp_path) -> None:
    _, s = await storages(tmp_path)
    s.put("docs", "a.md", "# Title\nBody")
    s.put("docs", "t.csv", "a,b\n1,2")
    s.put("docs", "p.png", b"\x89PNG\r\n")
    s.put("docs", "fake.pdf", b"not a pdf")
    assert "Body" in (await s.reader.text("docs", "a.md")).text
    assert (await s.reader.text("docs", "t.csv")).text == "a,b\n1,2"
    assert "cannot read" in ((await s.reader.text("docs", "p.png")).problem or "")
    assert "not what its name says" in ((await s.reader.text("docs", "fake.pdf")).problem or "")

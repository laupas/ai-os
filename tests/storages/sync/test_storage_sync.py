import pytest

from aios.entities.storages.storage_sync_source import StorageSyncSource
from aios.storages.storage_author import StorageAuthor
from aios.storages.storage_listener import StorageListener
from aios.storages.sync.storage_sync_error import StorageSyncError
from tests.storages.sync.fake_drive import FOLDER, FOLDER_URL
from tests.storages.sync.sync_world import SyncWorld


class Recorder(StorageListener):
    def __init__(self) -> None:
        self.changes: list[str] = []

    def changed(self, storage: str) -> None:
        self.changes.append(storage)


def library(s: SyncWorld) -> None:
    s.graph.files = {
        "SOP 1.pdf": (b"%PDF one", "c1"),
        "SOP 2.docx": (b"docx two", "c2"),
        "Released/SOP 3.pdf": (b"%PDF three", "c3"),
        "Released/old/SOP 4.md": (b"# four", "c4"),
        "notes.txt": (b"notes", "c5"),
    }


async def test_a_first_sync_brings_everything_and_records_where_it_came_from(tmp_path) -> None:
    async with SyncWorld(tmp_path) as s:
        library(s)
        recorder = Recorder()
        s.storages.listeners.append(recorder)
        result = await s.sync.run("qms", s.world.alice)
        assert (result.added, result.changed, result.removed) == (5, 0, 0)
        assert await s.storages.files.read("qms", "Released/old/SOP 4.md") == b"# four"
        entry = await s.storages.files.entry("qms", "SOP 1.pdf")
        assert entry is not None and entry.synced_from == "sharepoint"
        assert entry.source_url == "https://contoso.sharepoint.com/doc/SOP 1.pdf"
        assert recorder.changes == ["qms"]  # once, for the whole run
        # The download address got no token: it is signed in itself.
        assert set(s.graph.download_auth) == {None}
        state = s.state.read("qms")
        assert state.last_user == "alice" and not state.running and state.error is None


async def test_a_second_sync_fetches_only_what_changed_and_deletes_what_is_gone(tmp_path) -> None:
    async with SyncWorld(tmp_path) as s:
        library(s)
        await s.sync.run("qms", s.world.alice)
        s.graph.downloads.clear()
        s.graph.files["SOP 2.docx"] = (b"docx two, revised", "c2b")
        del s.graph.files["Released/old/SOP 4.md"]
        s.graph.files["New.pdf"] = (b"%PDF new", "c6")
        result = await s.sync.run("qms", s.world.alice)
        assert (result.added, result.changed, result.removed, result.unchanged) == (1, 1, 1, 3)
        assert sorted(s.graph.downloads) == ["New.pdf", "SOP 2.docx"]
        assert s.storages.files.file_paths("qms") == {
            "SOP 1.pdf",
            "SOP 2.docx",
            "Released/SOP 3.pdf",
            "notes.txt",
            "New.pdf",
        }
        assert not (s.storages.paths.files("qms") / "Released" / "old").exists()  # pruned
        assert await s.storages.files.versions("qms", "SOP 2.docx") == []  # no versions kept


async def test_a_file_put_there_by_hand_is_replaced_by_the_mirror(tmp_path) -> None:
    async with SyncWorld(tmp_path) as s:
        library(s)
        s.storages.put("qms", "stray.txt", "not from SharePoint")
        result = await s.sync.run("qms", s.world.alice)
        assert result.removed == 1 and "stray.txt" not in s.storages.files.file_paths("qms")


async def test_include_patterns_and_the_size_limit_leave_files_out(tmp_path) -> None:
    async with SyncWorld(tmp_path) as s:
        library(s)
        source = StorageSyncSource(connector="sharepoint", url=s.graph_url(), include=["**/*.pdf"])
        await s.storages.storage("qms", sync=source)
        s.storages.config = s.storages.config.model_copy(update={"max_file_mb": 1})
        s.graph.files["Big.pdf"] = (b"x" * (1024**2 + 1), "c9")
        result = await s.sync.run("qms", s.world.alice)
        assert s.storages.files.file_paths("qms") == {"SOP 1.pdf", "Released/SOP 3.pdf"}
        assert any("Big.pdf" in skipped for skipped in result.skipped)


async def test_a_throttled_call_waits_and_a_refused_token_is_renewed_once(tmp_path) -> None:
    async with SyncWorld(tmp_path) as s:
        library(s)
        s.graph.throttle.add("/v1.0/drives/d1/items/root/children")
        s.tokens.token_value = "stale"
        s.tokens.renewed_value = "good"
        result = await s.sync.run("qms", s.world.alice)
        assert result.added == 5 and s.tokens.renewals == 1


async def test_without_a_sign_in_nothing_is_touched_and_with_anyones_it_runs(tmp_path) -> None:
    """The run checks no right: whoever set up the sync (`manage_sync`) chose whose
    sign-in it reads with."""
    async with SyncWorld(tmp_path) as s:
        library(s)
        s.storages.put("qms", "kept.txt", "x")
        s.tokens.signed_in = set()
        with pytest.raises(StorageSyncError, match="no working sign-in"):
            await s.sync.run("qms", s.world.alice)
        assert s.storages.files.file_paths("qms") == {"kept.txt"}
        assert "no working sign-in" in (s.state.read("qms").error or "")
        s.tokens.signed_in = {"bob"}
        result = await s.sync.run("qms", s.world.bob)
        assert result.added == 5


async def test_a_next_page_on_another_host_is_refused(tmp_path) -> None:
    async with SyncWorld(tmp_path) as s:
        library(s)
        s.graph.foreign_next = True
        with pytest.raises(StorageSyncError, match="away from Microsoft Graph"):
            await s.sync.run("qms", s.world.alice)


async def test_a_run_cut_short_goes_on_where_it_stopped(tmp_path) -> None:
    async with SyncWorld(tmp_path) as s:
        library(s)
        await s.sync.run("qms", s.world.alice)
        # As if the last run had stopped before recording two of the files.
        state = s.state.read("qms")
        del state.files["notes.txt"]
        s.state.write("qms", state)
        s.graph.downloads.clear()
        result = await s.sync.run("qms", s.world.alice)
        assert s.graph.downloads == ["notes.txt"] and result.changed == 1


async def test_a_google_drive_folder_is_mirrored_with_its_google_files_exported(tmp_path) -> None:
    async with SyncWorld(tmp_path) as s:
        s.drive.items = {
            "a": ("top", "Plan.pdf", "application/pdf", b"%PDF plan", "m1"),
            "b": ("top", "Minutes", "application/vnd.google-apps.document", b"", "7"),
            "c": ("top", "Budget", "application/vnd.google-apps.spreadsheet", b"", "3"),
            "d": ("top", "Deck", "application/vnd.google-apps.presentation", b"", "2"),
            "e": ("top", "Survey", "application/vnd.google-apps.form", b"", "1"),
            "f": ("top", "Sub", FOLDER, b"", "1"),
            "g": ("f", "inner.txt", "text/plain", b"inner", "m2"),
        }
        source = StorageSyncSource(connector="google-drive", url=FOLDER_URL)
        await s.storages.storage("gdrive", sync=source)
        result = await s.sync.run("gdrive", s.world.alice)
        assert s.storages.files.file_paths("gdrive") == {
            "Plan.pdf",
            "Minutes.docx",
            "Budget.xlsx",
            "Deck.pdf",
            "Sub/inner.txt",
        }
        assert any("Survey" in skipped for skipped in result.skipped)
        assert await s.storages.files.read("gdrive", "Deck.pdf") == b"exported application/pdf"


async def test_one_run_per_storage_at_a_time(tmp_path) -> None:
    async with SyncWorld(tmp_path) as s:
        s.sync._running.add("qms")  # as if a run were going on
        with pytest.raises(StorageSyncError) as raised:
            await s.sync.run("qms", s.world.alice)
        assert raised.value.busy


async def test_a_synced_storage_is_read_only_for_people_and_agents(tmp_path) -> None:
    async with SyncWorld(tmp_path) as s:
        from aios.entities.agents.data_access import DataAccess

        storage = await s.storages.storage(
            "qms",
            sync=StorageSyncSource(connector="sharepoint", url=s.graph_url()),
            writers=["everyone"],
            agents={"writer": DataAccess.WRITE},
        )
        alice = s.world.alice
        assert not s.storages.access.can_write(storage, alice)
        assert s.storages.access.agent_access(storage, "writer", alice) is DataAccess.READ
        refusal = s.storages.access.refusal("qms", "writer", alice, None, write=True)
        assert refusal is not None and "mirrors a folder" in refusal
        # The sync itself still writes there.
        await s.storages.files.write("qms", "x.txt", b"x", StorageAuthor(synced_from="sharepoint"))

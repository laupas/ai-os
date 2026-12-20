import asyncio

from aios.conversations.thread_opener import ThreadOpener
from aios.entities.storages.storage_sync_source import StorageSyncSource
from aios.entities.triggers.trigger_run_outcome import TriggerRunOutcome
from aios.entities.users.permission import Permission
from tests.web.console import ALICE, BOB, Console

SHAREPOINT = "https://contoso.sharepoint.com/sites/QMS/Shared%20Documents/Current"
STORAGE = {
    "name": "qms",
    "title": "QMS",
    "available_to": ["everyone"],
    "writers": ["everyone"],
    "sync": {"connector": "sharepoint", "url": SHAREPOINT},
}
TRIGGER = {"name": "sync-qms", "sync": "qms", "user_id": "alice", "cron": ["0 * * * *"]}


async def test_a_storage_mirrors_a_folder_only_through_a_connector_that_can_read_it(
    tmp_path,
) -> None:
    async with Console(tmp_path) as c:
        admin = c.headers(ALICE, write=True)
        for bad in (
            {"sync": {"connector": "sharepoint", "url": "https://example.com/folder"}},
            {"sync": {"connector": "nope", "url": SHAREPOINT}},
        ):
            response = await c.client.post("/api/storages", json={**STORAGE, **bad}, headers=admin)
            assert response.status == 400, bad
        made = await c.client.post("/api/storages", json=STORAGE, headers=admin)
        assert made.status == 201, await made.text()
        row = (await made.json())["sync"]
        assert row["service"] == "SharePoint" and row["triggers"] == []
        assert not (await made.json())["can_write"]  # read-only, writers or not
        upload = await c.client.put(
            "/api/storages/qms/file",
            params={"path": "a.md"},
            data=b"x",
            headers={**admin, "Content-Type": "application/octet-stream"},
        )
        assert upload.status == 403


async def test_only_who_sets_up_syncs_makes_a_sync_trigger_for_anyone_who_is_told(
    tmp_path, monkeypatch
) -> None:
    told: list[tuple[str, str]] = []

    async def opened(self, user, title, channels=None, *, kind=None, skip=None):  # type: ignore[no-untyped-def]
        told.append((user.id, title))
        return []

    monkeypatch.setattr(ThreadOpener, "open", opened)
    async with Console(tmp_path) as c:
        admin = c.headers(ALICE, write=True)
        await c.client.post("/api/storages", json=STORAGE, headers=admin)
        await c.client.post(
            "/api/storages", json={**STORAGE, "name": "plain", "sync": None}, headers=admin
        )
        bobs = {**TRIGGER, "name": "sync-bob", "user_id": "bob"}
        await c.grant("member", Permission.MANAGE_TRIGGERS)
        refused = await c.client.post(
            "/api/triggers", json=bobs, headers=c.headers(BOB, write=True)
        )
        assert refused.status == 403  # manage_triggers is not enough
        made_for_bob = await c.client.post("/api/triggers", json=bobs, headers=admin)
        assert made_for_bob.status == 201, await made_for_bob.text()
        [(whom, text)] = told
        assert whom == "bob" and "Alice set up a sync that reads with your sign-in" in text
        await c.grant("member", Permission.MANAGE_SYNC)
        own = await c.client.post(
            "/api/triggers",
            json={**TRIGGER, "name": "sync-own", "user_id": "alice"},
            headers=c.headers(BOB, write=True),
        )
        assert own.status == 201, await own.text()  # for anyone, with manage_sync
        assert (
            await c.client.post("/api/triggers", json={**TRIGGER, "sync": "plain"}, headers=admin)
        ).status == 400
        made = await c.client.post("/api/triggers", json=TRIGGER, headers=admin)
        assert made.status == 201, await made.text()
        listed = await (await c.client.get("/api/triggers", headers=c.headers(ALICE))).json()
        assert listed["storages"] == [{"id": "qms", "title": "QMS", "url": SHAREPOINT}]
        checked = await c.client.get(
            "/api/storages/sync-check",
            params={"url": SHAREPOINT, "user_id": "bob"},
            headers=c.headers(ALICE),
        )
        found = await checked.json()
        assert found["service"] == "SharePoint" and found["problem"] is None
        assert [x["name"] for x in found["connectors"]] == ["sharepoint"]
        stored = c.triggers.get("sync-qms")
        assert stored is not None and stored.sync == "qms" and stored.agent is None
        # The storage it syncs is not deleted under it.
        assert (await c.client.delete("/api/storages/qms", headers=admin)).status == 409


async def test_sync_now_runs_the_trigger_and_says_why_it_failed(tmp_path) -> None:
    async with Console(tmp_path) as c:
        admin = c.headers(ALICE, write=True)
        await c.client.post("/api/storages", json=STORAGE, headers=admin)
        assert (await c.client.post("/api/storages/qms/sync", headers=admin)).status == 409
        await c.client.post("/api/triggers", json=TRIGGER, headers=admin)
        started = await c.client.post("/api/storages/qms/sync", headers=admin)
        assert started.status == 202
        for _ in range(50):
            runs = c.trigger_runs.of("sync-qms", 1)
            if runs and runs[0].outcome is not None and runs[0].finished_at is not None:
                break
            await asyncio.sleep(0.02)
        assert runs[0].outcome is TriggerRunOutcome.FAILED
        assert "no working sign-in" in (runs[0].error or "")
        listed = await (await c.client.get("/api/storages", headers=c.headers(ALICE))).json()
        assert "no working sign-in" in listed["storages"][0]["sync"]["error"]
        assert (
            await c.client.post("/api/storages/qms/sync", headers=c.headers(BOB, write=True))
        ).status == 403


async def test_a_renamed_storage_takes_its_sync_trigger_along(tmp_path) -> None:
    async with Console(tmp_path) as c:
        from aios.renames.rename_kind import RenameKind
        from aios.renames.storage_references import StorageReferences

        s = c.knowledge.storages
        await s.storage("qms", sync=StorageSyncSource(connector="sharepoint", url=SHAREPOINT))
        await c.client.post("/api/triggers", json=TRIGGER, headers=c.headers(ALICE, write=True))
        references = StorageReferences(s.storages, c.knowledge.collections, s.remover, c.triggers)
        assert references.uses(RenameKind.STORAGE, "qms") == ["trigger sync-qms"]
        await references.apply(RenameKind.STORAGE, "qms", "released")
        assert c.triggers.get("sync-qms").sync == "released"  # type: ignore[union-attr]
        assert references.uses(RenameKind.CONNECTOR, "sharepoint") == ["storage qms"]
        await references.apply(RenameKind.CONNECTOR, "sharepoint", "m365-files")
        assert s.storages.get("qms").sync.connector == "m365-files"  # type: ignore[union-attr]

import asyncio

from aios.entities.spaces.space_sync_source import SpaceSyncSource
from aios.entities.triggers.trigger_run_outcome import TriggerRunOutcome
from tests.web.console import ALICE, BOB, Console

SHAREPOINT = "https://contoso.sharepoint.com/sites/QMS/Shared%20Documents/Current"
SPACE = {
    "name": "qms",
    "title": "QMS",
    "available_to": ["everyone"],
    "writers": ["everyone"],
    "sync": {"connector": "sharepoint", "url": SHAREPOINT},
}
TRIGGER = {"name": "sync-qms", "sync": "qms", "user_id": "alice", "cron": ["0 * * * *"]}


async def test_a_space_mirrors_a_folder_only_through_a_connector_that_can_read_it(
    tmp_path,
) -> None:
    async with Console(tmp_path) as c:
        admin = c.headers(ALICE, write=True)
        for bad in (
            {"sync": {"connector": "sharepoint", "url": "https://example.com/folder"}},
            {"sync": {"connector": "nope", "url": SHAREPOINT}},
        ):
            response = await c.client.post("/api/spaces", json={**SPACE, **bad}, headers=admin)
            assert response.status == 400, bad
        made = await c.client.post("/api/spaces", json=SPACE, headers=admin)
        assert made.status == 201, await made.text()
        row = (await made.json())["sync"]
        assert row["service"] == "SharePoint" and row["triggers"] == []
        assert not (await made.json())["can_write"]  # read-only, writers or not
        upload = await c.client.put(
            "/api/spaces/qms/file",
            params={"path": "a.md"},
            data=b"x",
            headers={**admin, "Content-Type": "application/octet-stream"},
        )
        assert upload.status == 403


async def test_only_administrators_make_a_sync_trigger_and_only_for_an_administrator(
    tmp_path,
) -> None:
    async with Console(tmp_path) as c:
        admin = c.headers(ALICE, write=True)
        await c.client.post("/api/spaces", json=SPACE, headers=admin)
        await c.client.post(
            "/api/spaces", json={**SPACE, "name": "plain", "sync": None}, headers=admin
        )
        assert (
            await c.client.post("/api/triggers", json={**TRIGGER, "user_id": "bob"}, headers=admin)
        ).status == 400
        assert (
            await c.client.post("/api/triggers", json={**TRIGGER, "sync": "plain"}, headers=admin)
        ).status == 400
        made = await c.client.post("/api/triggers", json=TRIGGER, headers=admin)
        assert made.status == 201, await made.text()
        listed = await (await c.client.get("/api/triggers", headers=c.headers(ALICE))).json()
        assert listed["spaces"] == [{"id": "qms", "title": "QMS"}]
        stored = c.triggers.get("sync-qms")
        assert stored is not None and stored.sync == "qms" and stored.agent is None
        # The space it syncs is not deleted under it.
        assert (await c.client.delete("/api/spaces/qms", headers=admin)).status == 409


async def test_sync_now_runs_the_trigger_and_says_why_it_failed(tmp_path) -> None:
    async with Console(tmp_path) as c:
        admin = c.headers(ALICE, write=True)
        await c.client.post("/api/spaces", json=SPACE, headers=admin)
        assert (await c.client.post("/api/spaces/qms/sync", headers=admin)).status == 409
        await c.client.post("/api/triggers", json=TRIGGER, headers=admin)
        started = await c.client.post("/api/spaces/qms/sync", headers=admin)
        assert started.status == 202
        for _ in range(50):
            runs = c.trigger_runs.of("sync-qms", 1)
            if runs and runs[0].outcome is not None and runs[0].finished_at is not None:
                break
            await asyncio.sleep(0.02)
        assert runs[0].outcome is TriggerRunOutcome.FAILED
        assert "no working sign-in" in (runs[0].error or "")
        listed = await (await c.client.get("/api/spaces", headers=c.headers(ALICE))).json()
        assert "no working sign-in" in listed["spaces"][0]["sync"]["error"]
        assert (
            await c.client.post("/api/spaces/qms/sync", headers=c.headers(BOB, write=True))
        ).status == 403


async def test_a_renamed_space_takes_its_sync_trigger_along(tmp_path) -> None:
    async with Console(tmp_path) as c:
        from aios.renames.rename_kind import RenameKind
        from aios.renames.space_references import SpaceReferences

        s = c.knowledge.spaces
        await s.space("qms", sync=SpaceSyncSource(connector="sharepoint", url=SHAREPOINT))
        await c.client.post("/api/triggers", json=TRIGGER, headers=c.headers(ALICE, write=True))
        references = SpaceReferences(s.spaces, c.knowledge.collections, s.remover, c.triggers)
        assert references.uses(RenameKind.SPACE, "qms") == ["trigger sync-qms"]
        await references.apply(RenameKind.SPACE, "qms", "released")
        assert c.triggers.get("sync-qms").sync == "released"  # type: ignore[union-attr]
        assert references.uses(RenameKind.CONNECTOR, "sharepoint") == ["space qms"]
        await references.apply(RenameKind.CONNECTOR, "sharepoint", "m365-files")
        assert s.spaces.get("qms").sync.connector == "m365-files"  # type: ignore[union-attr]

from datetime import UTC, datetime

from aios.entities.artifacts.artifact import Artifact
from aios.entities.artifacts.artifact_format import ArtifactFormat
from aios.entities.conversations.conversation import Conversation
from tests.web.console import ALICE, BOB, Console

STORAGE = {
    "name": "team",
    "title": "Team files",
    "description": "What the team keeps.",
    "available_to": ["everyone"],
    "writers": [],
    "agents": {"messenger": "ask"},
}


async def make(c: Console, **fields) -> None:
    made = await c.client.post(
        "/api/storages", json={**STORAGE, **fields}, headers=c.headers(ALICE, write=True)
    )
    assert made.status == 201, await made.text()


async def upload(c: Console, path: str, data: bytes, who: str = ALICE, storage: str = "team"):
    return await c.client.put(
        f"/api/storages/{storage}/file",
        params={"path": path},
        data=data,
        headers={**c.headers(who, write=True), "Content-Type": "application/octet-stream"},
    )


async def test_administrators_make_storages_and_writers_keep_files(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await make(c)
        stored = c.knowledge.storages.storages.get("team")
        assert stored is not None and stored.agents == {"messenger": "ask"}
        assert (await upload(c, "reports/a.md", b"# A")).status == 201
        listed = await (await c.client.get("/api/storages", headers=c.headers(ALICE))).json()
        row = listed["storages"][0]
        assert row["name"] == "team" and row["can_write"] and row["usage"] == 3
        assert "messenger" in listed["agents"] and listed["administrator"]

        top = await c.client.get("/api/storages/team/files", headers=c.headers(ALICE))
        assert [e["path"] for e in (await top.json())["entries"]] == ["reports"]
        shown = await c.client.get(
            "/api/storages/team/file", params={"path": "reports/a.md"}, headers=c.headers(ALICE)
        )
        assert shown.status == 200 and await shown.text() == "# A"
        assert shown.headers["Content-Type"].startswith("text/plain")
        assert "sandbox" in shown.headers["Content-Security-Policy"]

        assert (await upload(c, "reports/a.md", b"# A again")).status == 201
        versions = await (
            await c.client.get(
                "/api/storages/team/versions",
                params={"path": "reports/a.md"},
                headers=c.headers(ALICE),
            )
        ).json()
        old = versions["versions"][0]["id"]
        restored = await c.client.post(
            "/api/storages/team/restore",
            json={"path": "reports/a.md", "version": old},
            headers=c.headers(ALICE, write=True),
        )
        assert restored.status == 200
        assert await c.knowledge.storages.files.read("team", "reports/a.md") == b"# A"

        moved = await c.client.post(
            "/api/storages/team/move",
            json={"path": "reports", "to": "archive/2026"},
            headers=c.headers(ALICE, write=True),
        )
        assert moved.status == 200
        made = await c.client.post(
            "/api/storages/team/folders", json={"path": "new"}, headers=c.headers(ALICE, write=True)
        )
        assert made.status == 201
        deleted = await c.client.delete(
            "/api/storages/team/file", params={"path": "new"}, headers=c.headers(ALICE, write=True)
        )
        assert deleted.status == 200
        assert (
            await c.client.delete("/api/storages/team", headers=c.headers(ALICE, write=True))
        ).status == 200
        assert not c.knowledge.storages.paths.folder("team").exists()


async def test_a_reader_reads_but_does_not_change_and_others_see_nothing(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await make(c)
        await make(c, name="secret", available_to=["group:hr"])
        await upload(c, "a.md", b"x")
        listed = await (await c.client.get("/api/storages", headers=c.headers(BOB))).json()
        assert [s["name"] for s in listed["storages"]] == ["team"]
        assert not listed["storages"][0]["can_write"] and "agents" not in listed["storages"][0]
        assert (
            await c.client.get(
                "/api/storages/team/file", params={"path": "a.md"}, headers=c.headers(BOB)
            )
        ).status == 200
        assert (await upload(c, "b.md", b"x", who=BOB)).status == 403
        assert (
            await c.client.get("/api/storages/secret/files", headers=c.headers(BOB))
        ).status == 404
        bob = c.headers(BOB, write=True)
        assert (
            await c.client.post("/api/storages", json={**STORAGE, "name": "x"}, headers=bob)
        ).status == 403


async def test_files_are_checked_on_the_way_in_and_out(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await make(c)
        c.knowledge.storages.config = c.knowledge.storages.config.model_copy(
            update={"max_file_mb": 1}
        )
        assert (await upload(c, "big.bin", b"x" * (1024**2 + 10))).status == 413
        assert (await upload(c, "../escape.md", b"x")).status == 400
        assert (await upload(c, ".hidden", b"x")).status == 400
        assert (await upload(c, "page.html", b"<script>alert(1)</script>")).status == 201
        assert (await upload(c, "tool.exe", b"MZ")).status == 201
        page = await c.client.get(
            "/api/storages/team/file", params={"path": "page.html"}, headers=c.headers(ALICE)
        )
        assert "sandbox allow-scripts" in page.headers["Content-Security-Policy"]
        assert "connect-src 'none'" in page.headers["Content-Security-Policy"]
        tool = await c.client.get(
            "/api/storages/team/file", params={"path": "tool.exe"}, headers=c.headers(ALICE)
        )
        assert tool.headers["Content-Disposition"].startswith("attachment")
        assert tool.headers["X-Content-Type-Options"] == "nosniff"


async def test_an_artifact_is_kept_from_a_conversation_the_caller_may_read(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await make(c, writers=["everyone"])
        now = datetime(2026, 12, 1, tzinfo=UTC)
        for cid, who in (("mine", "bob"), ("theirs", "alice")):
            await c.world.conversations.put(
                Conversation(id=cid, participants=[who], created_at=now, updated_at=now)
            )
        for aid, cid in (("a" * 16, "mine"), ("b" * 16, "theirs")):
            await c.artifacts.put(
                Artifact(
                    id=aid,
                    conversation_id=cid,
                    user_id="bob",
                    title="Weekly report",
                    format=ArtifactFormat.MARKDOWN,
                    content="# Week",
                    created_at=now,
                )
            )
        bob = c.headers(BOB, write=True)
        kept = await c.client.post(
            "/api/storages/team/from-artifact",
            json={"artifact": "a" * 16, "path": "reports"},
            headers=bob,
        )
        assert kept.status == 201, await kept.text()
        entry = await kept.json()
        assert entry["path"] == "reports/Weekly-report.md" and entry["ai_generated"]
        shown = await c.client.get(
            "/api/storages/team/file",
            params={"path": "reports/Weekly-report.md"},
            headers=c.headers(BOB),
        )
        assert shown.headers["X-AI-Generated"] == "true"
        refused = await c.client.post(
            "/api/storages/team/from-artifact", json={"artifact": "b" * 16}, headers=bob
        )
        assert refused.status == 404

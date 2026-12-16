from aios.entities.embeds.embed import Embed
from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from tests.knowledge.documents import Documents
from tests.web.console import ALICE, BOB, Console

COLLECTION = {
    "name": "sops",
    "title": "Released SOPs",
    "description": "The QMS SOPs.",
    "agents": ["messenger"],
    "available_to": ["everyone"],
    "sources": [{"type": "upload"}],
}
SITE = "https://intranet.example.com"


async def upload(c: Console, name: str, data: bytes, collection: str = "sops"):
    return await c.client.post(
        f"/api/knowledge/{collection}/files",
        params={"name": name},
        data=data,
        headers={**c.headers(ALICE, write=True), "Content-Type": "application/octet-stream"},
    )


async def test_administrators_add_index_search_and_delete_a_collection(tmp_path) -> None:
    async with Console(tmp_path) as c:
        admin = c.headers(ALICE, write=True)
        created = await c.client.post("/api/knowledge", json=COLLECTION, headers=admin)
        assert created.status == 201, await created.text()
        stored = c.knowledge.collections.get("sops")
        assert stored is not None and stored.agents == ["messenger"]
        await c.knowledge.job.wait("sops")

        uploaded = await upload(
            c, "SOP_QMS_DEV_001.pdf", Documents.pdf(["Report a deviation within 24 hours."])
        )
        assert uploaded.status == 201, await uploaded.text()
        await c.knowledge.job.wait("sops")

        listed = await (await c.client.get("/api/knowledge", headers=c.headers(ALICE))).json()
        row = listed["collections"][0]
        assert row["name"] == "sops" and row["files"] == 1
        assert row["status"]["state"] == "ready" and row["status"]["documents"] == 1
        assert "messenger" in listed["agents"] and ".pdf" in listed["extensions"]

        found = await c.client.get(
            "/api/knowledge/sops/search", params={"q": "deviation"}, headers=c.headers(ALICE)
        )
        hits = (await found.json())["hits"]
        assert hits[0]["name"] == "SOP_QMS_DEV_001.pdf" and hits[0]["page"] == 1

        files = await (
            await c.client.get("/api/knowledge/sops/files", headers=c.headers(ALICE))
        ).json()
        assert [f["name"] for f in files["files"]] == ["SOP_QMS_DEV_001.pdf"]
        download = await c.client.get(
            "/api/knowledge/sops/files/SOP_QMS_DEV_001.pdf", headers=c.headers(ALICE)
        )
        assert download.status == 200 and download.headers["Content-Disposition"] == "attachment"

        assert (await c.client.post("/api/knowledge/sops/reindex", headers=admin)).status == 200
        await c.knowledge.job.wait("sops")
        assert (await c.client.delete("/api/knowledge/sops", headers=admin)).status == 200
        assert c.knowledge.collections.get("sops") is None
        assert not c.knowledge.paths.folder("sops").exists()


async def test_only_administrators_manage_collections(tmp_path) -> None:
    async with Console(tmp_path) as c:
        bob = c.headers(BOB, write=True)
        assert (await c.client.get("/api/knowledge", headers=c.headers(BOB))).status == 403
        assert (await c.client.post("/api/knowledge", json=COLLECTION, headers=bob)).status == 403
        assert (await c.client.get("/api/settings/knowledge", headers=c.headers(BOB))).status == 403


async def test_a_bad_collection_is_refused(tmp_path) -> None:
    async with Console(tmp_path) as c:
        admin = c.headers(ALICE, write=True)
        (tmp_path / "mnt").mkdir()
        for bad in [
            {"name": "Bad Name"},
            {"agents": ["nobody"]},
            {"sources": [{"type": "path", "path": str(tmp_path / "data")}]},
            {"sources": [{"type": "path", "path": "/proc"}]},
            {"sources": [{"type": "path", "path": str(tmp_path / "missing")}]},
            {"sources": [{"type": "upload"}, {"type": "upload"}]},
            {"sources": [{"type": "upload", "link_base": "javascript:alert(1)"}]},
            {"sources": [{"type": "ftp"}]},
            {"available_to": ["alice"]},
        ]:
            response = await c.client.post(
                "/api/knowledge", json={**COLLECTION, **bad}, headers=admin
            )
            assert response.status == 400, bad
        good = {**COLLECTION, "sources": [{"type": "path", "path": str(tmp_path / "mnt")}]}
        assert (await c.client.post("/api/knowledge", json=good, headers=admin)).status == 201
        assert (await c.client.post("/api/knowledge", json=good, headers=admin)).status == 409


async def test_uploads_are_checked_and_capped(tmp_path) -> None:
    async with Console(tmp_path) as c:
        c.knowledge.max_bytes = 1000
        await c.client.post("/api/knowledge", json=COLLECTION, headers=c.headers(ALICE, write=True))
        assert (await upload(c, "big.md", b"x" * 2000)).status == 413
        assert (await upload(c, "fake.pdf", b"not a pdf")).status == 400
        assert (await upload(c, "../escape.md", b"text")).status == 400
        assert (await upload(c, "tool.exe", b"MZ")).status == 400
        assert (await upload(c, "ok.md", b"fine")).status == 201
        assert (await upload(c, "ok.md", b"fine", collection="nope")).status == 404


async def test_a_collection_without_an_upload_source_takes_no_uploads(tmp_path) -> None:
    async with Console(tmp_path) as c:
        (tmp_path / "mnt").mkdir()
        body = {**COLLECTION, "sources": [{"type": "path", "path": str(tmp_path / "mnt")}]}
        await c.client.post("/api/knowledge", json=body, headers=c.headers(ALICE, write=True))
        assert (await upload(c, "a.md", b"x")).status == 409


async def test_an_embedded_chat_answers_only_from_collections_granted_to_its_agent(
    tmp_path,
) -> None:
    async with Console(tmp_path) as c:
        admin = c.headers(ALICE, write=True)
        await c.agent_world.update("messenger", available_to=["everyone"])
        await c.client.post("/api/knowledge", json=COLLECTION, headers=admin)
        embed = {
            "name": "qms",
            "title": "QMS Helpdesk",
            "agent": "messenger",
            "available_to": ["everyone"],
            "allowed_origins": [SITE],
        }
        listed = await (await c.client.get("/api/embeds", headers=c.headers(ALICE))).json()
        assert listed["knowledge"][0]["name"] == "sops"
        for bad in (["nope"], ["sops"]):
            agent = "calendar" if bad == ["sops"] else "messenger"
            response = await c.client.post(
                "/api/embeds", json={**embed, "agent": agent, "knowledge": bad}, headers=admin
            )
            assert response.status == 400, bad
        saved = await c.client.post(
            "/api/embeds", json={**embed, "knowledge": ["sops"]}, headers=admin
        )
        assert saved.status == 201, await saved.text()
        # A collection an embed answers from is not deleted under it.
        assert (await c.client.delete("/api/knowledge/sops", headers=admin)).status == 409


async def test_an_anonymous_embeds_guest_must_be_in_the_collections_audience(tmp_path) -> None:
    async with Console(tmp_path) as c:
        admin = c.headers(ALICE, write=True)
        await c.world.groups.put(Group(id="guest", name="Guests", permissions={Permission.CHAT}))
        await c.world.users.put(User(id="guest", name="Guest", group_ids=["guest"]))
        await c.agent_world.update("messenger", available_to=["group:guest"])
        await c.client.post(
            "/api/knowledge", json={**COLLECTION, "available_to": ["group:staff"]}, headers=admin
        )
        embed = {
            "name": "qms",
            "title": "QMS Helpdesk",
            "agent": "messenger",
            "available_to": ["group:guest"],
            "allowed_origins": [SITE],
            "access": "anonymous",
            "guest_user": "guest",
            "knowledge": ["sops"],
        }
        refused = await c.client.post("/api/embeds", json=embed, headers=admin)
        assert refused.status == 400 and "not available to Guest" in await refused.text()
        await c.client.put(
            "/api/knowledge/sops",
            json={**COLLECTION, "available_to": ["group:guest"]},
            headers=admin,
        )
        assert (await c.client.post("/api/embeds", json=embed, headers=admin)).status == 201


async def test_an_embed_bound_to_a_collection_its_user_may_not_use_is_refused(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await c.agent_world.update("messenger", available_to=["everyone"])
        await c.knowledge.collection("sops", agents=["messenger"], available_to=["group:staff"])
        embed = Embed(
            id="qms",
            title="QMS",
            agent="messenger",
            available_to=["everyone"],
            allowed_origins=[SITE],
            knowledge=["sops"],
        )
        bob = c.world.users.get("bob")
        assert bob is not None
        assert "not available to Bob" in (c.embed_access.refusal(bob, embed) or "")


async def test_knowledge_settings_offer_the_models_and_keep_keys_secret(tmp_path) -> None:
    async with Console(tmp_path) as c:
        admin = c.headers(ALICE, write=True)
        state = await (
            await c.client.get("/api/settings/knowledge", headers=c.headers(ALICE))
        ).json()
        assert state["provider"] == "local" and state["available"] is False
        assert "multilingual-e5-small" in [m["name"] for m in state["models"]]
        saved = await c.client.put(
            "/api/settings/knowledge",
            json={"values": {"AIOS_KNOWLEDGE_PROVIDER": "openai", "OPENAI_API_KEY": "sk-test"}},
            headers=admin,
        )
        state = await saved.json()
        assert state["provider"] == "openai" and state["available"] is True
        key = next(f for f in state["fields"] if f["variable"] == "OPENAI_API_KEY")
        assert key["secret"] and key["value"] is None
        bad = await c.client.put(
            "/api/settings/knowledge",
            json={"values": {"AIOS_KNOWLEDGE_PROVIDER": "x"}},
            headers=admin,
        )
        assert bad.status == 400
        assert state["rerank"] is False and state["rerank_model"] == "haiku"
        voyage = await (
            await c.client.put(
                "/api/settings/knowledge",
                json={
                    "values": {
                        "AIOS_KNOWLEDGE_PROVIDER": "voyage",
                        "VOYAGE_API_KEY": "pa-test",
                        "AIOS_KNOWLEDGE_RERANK": "claude",
                    }
                },
                headers=admin,
            )
        ).json()
        assert voyage["provider"] == "voyage" and voyage["available"] is True
        assert voyage["model"] == "voyage:voyage-3.5" and voyage["rerank"] is True
        assert next(f for f in voyage["fields"] if f["variable"] == "VOYAGE_API_KEY")["secret"]
        wrong = await c.client.put(
            "/api/settings/knowledge",
            json={"values": {"AIOS_KNOWLEDGE_RERANK": "yes"}},
            headers=admin,
        )
        assert wrong.status == 400

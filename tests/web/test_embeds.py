import asyncio

from aios.config.web_auth_config import WebAuthConfig
from aios.entities.embeds.embed import Embed
from tests.fakes.fake_engine import FakeEngine
from tests.web.console import ALICE, Console

PICK = WebAuthConfig(mode="pick")
W = {"X-Aios": "1"}
SITE = "https://intranet.example.com"


async def _setup(c: Console, **overrides: object) -> None:
    await c.agent_world.update("messenger", available_to=["group:member"])
    values: dict[str, object] = {
        "id": "qms",
        "title": "QMS Helpdesk",
        "agent": "messenger",
        "available_to": ["group:member"],
        "allowed_origins": [SITE],
        "metadata": {
            "static": {"site": "QMS"},
            "fields": {
                "type": "object",
                "properties": {"topic": {"type": "string", "maxLength": 20}},
            },
        },
        **overrides,
    }
    await c.embeds.put(Embed.model_validate(values))


async def _sign_in(c: Console, user_id: str) -> None:
    c.client.session.cookie_jar.clear()
    await c.client.post("/api/login", json={"user_id": user_id}, headers=W)


async def _connect(c: Console, user_id: str = "bob", embed: str = "qms") -> str:
    """The frame starts a handoff, the user confirms it in the console, the frame
    collects its token. Returns the token; the browser holds no cookie after."""
    c.client.session.cookie_jar.clear()
    started = await (await c.client.post(f"/embed/{embed}/handoffs")).json()
    await _sign_in(c, user_id)
    path = f"/api/embeds/{embed}/handoffs/{started['id']}"
    shown = await (await c.client.get(path)).json()
    assert shown["code"] == started["code"] and shown["allowed_origins"] == [SITE]
    assert (await c.client.post(path, headers=W)).status == 200
    c.client.session.cookie_jar.clear()
    collected = await c.client.get(
        f"/embed/{embed}/handoffs/{started['id']}", headers={"X-Handoff-Secret": started["secret"]}
    )
    assert collected.status == 200
    return (await collected.json())["token"]


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _settle(c: Console, engine: FakeEngine, turns: int) -> None:
    for _ in range(100):
        if len(engine.requests) >= turns:
            break
        await asyncio.sleep(0.01)
    await asyncio.sleep(0.02)


async def test_a_frame_signs_in_and_chats_with_the_embeds_agent(tmp_path) -> None:
    engine = FakeEngine(reply="Hello from the agent")
    async with Console(tmp_path, engine=engine, auth=PICK) as c:
        await _setup(c)
        info = await (await c.client.get("/embed/qms/info")).json()
        assert info["title"] == "QMS Helpdesk"
        token = await _connect(c)

        started = await c.client.post(
            "/embed/qms/conversations",
            json={"text": "What is a CAPA?", "page": {"topic": "capa", "other": "dropped"}},
            headers=_bearer(token),
        )
        assert started.status == 201
        cid = (await started.json())["id"]
        await _settle(c, engine, 1)
        request = engine.requests[0]
        assert request.conversation.agent == "messenger"
        assert request.binding.channel == "embed" and request.binding.address == "qms"
        assert request.user.id == "bob"
        context = request.conversation.context
        assert context is not None
        assert context.settings == {"site": "QMS"} and context.page == {"topic": "capa"}

        listed = await (
            await c.client.get("/embed/qms/conversations", headers=_bearer(token))
        ).json()
        assert [r["id"] for r in listed["conversations"]] == [cid]
        read = await (
            await c.client.get(f"/embed/qms/conversations/{cid}", headers=_bearer(token))
        ).json()
        assert [m["text"] for m in read["messages"]] == ["What is a CAPA?", "Hello from the agent"]
        said = await c.client.post(
            f"/embed/qms/conversations/{cid}/messages",
            json={"text": "Thanks"},
            headers=_bearer(token),
        )
        assert said.status == 202
        await _settle(c, engine, 2)
        assert engine.requests[1].conversation.id == cid

        assert (await c.client.post("/embed/qms/logout", headers=_bearer(token))).status == 200
        assert (
            await c.client.get("/embed/qms/conversations", headers=_bearer(token))
        ).status == 401


async def test_a_frames_token_opens_only_that_embed_and_never_the_console(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await _setup(c)
        await c.embeds.put(
            Embed(
                id="other",
                title="Other",
                agent="messenger",
                available_to=["group:member"],
                allowed_origins=[SITE],
            )
        )
        token = await _connect(c)
        assert (await c.client.get("/api/conversations", headers=_bearer(token))).status == 403
        assert (
            await c.client.get("/embed/other/conversations", headers=_bearer(token))
        ).status == 401
        # The console's cookie is no way into a frame's routes either.
        await _sign_in(c, "bob")
        assert (await c.client.get("/embed/qms/conversations")).status == 401
        sessions = await (await c.client.get("/api/sessions")).json()
        assert sorted(str(s["embed"]) for s in sessions["sessions"]) == ["None", "None", "qms"]


async def test_a_handoff_is_collected_once_and_only_with_its_secret(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await _setup(c)
        started = await (await c.client.post("/embed/qms/handoffs")).json()
        path = f"/embed/qms/handoffs/{started['id']}"
        waiting = await c.client.get(path, headers={"X-Handoff-Secret": started["secret"]})
        assert waiting.status == 202
        assert (await c.client.get(path, headers={"X-Handoff-Secret": "wrong"})).status == 404
        await _sign_in(c, "bob")
        assert (
            await c.client.post(f"/api{path.replace('/embed/', '/embeds/', 1)}", headers=W)
        ).status == 200
        # Confirmed once: a second confirmation finds nothing to confirm.
        assert (
            await c.client.post(f"/api{path.replace('/embed/', '/embeds/', 1)}", headers=W)
        ).status == 404
        c.client.session.cookie_jar.clear()
        assert (
            await c.client.get(path, headers={"X-Handoff-Secret": started["secret"]})
        ).status == 200
        assert (
            await c.client.get(path, headers={"X-Handoff-Secret": started["secret"]})
        ).status == 404


async def test_only_users_the_embed_and_its_agent_are_available_to_may_use_it(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await _setup(c, available_to=None)  # administrators only
        started = await (await c.client.post("/embed/qms/handoffs")).json()
        await _sign_in(c, "bob")
        refused = await c.client.post(f"/api/embeds/qms/handoffs/{started['id']}", headers=W)
        assert refused.status == 403
        token = await _connect(c, "alice")
        assert (
            await c.client.get("/embed/qms/conversations", headers=_bearer(token))
        ).status == 200

        await _setup(c)
        bob = await _connect(c, "bob")
        await c.agent_world.update("messenger", available_to=None)
        assert (await c.client.get("/embed/qms/conversations", headers=_bearer(bob))).status == 401
        await _setup(c, enabled=False)
        assert (await c.client.get("/embed/qms/info")).status == 404
        assert (
            await c.client.get("/embed/qms/conversations", headers=_bearer(token))
        ).status == 401


async def test_page_values_that_do_not_fit_the_schema_are_refused(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await _setup(c)
        token = await _connect(c)
        refused = await c.client.post(
            "/embed/qms/conversations",
            json={"text": "hi", "page": {"topic": "x" * 50}},
            headers=_bearer(token),
        )
        assert refused.status == 400 and "topic" in await refused.text()


async def test_conversations_from_elsewhere_are_not_reachable_from_a_frame(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await _setup(c)
        await _sign_in(c, "bob")
        own = await c.client.post("/api/conversations", json={"text": "hi"}, headers=W)
        cid = (await own.json())["id"]
        token = await _connect(c)
        assert (
            await c.client.get(f"/embed/qms/conversations/{cid}", headers=_bearer(token))
        ).status == 404
        answer = await c.client.post(
            "/embed/qms/approvals/nope", json={"answer": "yes"}, headers=_bearer(token)
        )
        assert answer.status == 404


async def test_only_the_embeds_page_may_be_framed_and_only_by_its_sites(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await _setup(c)
        page = await c.client.get("/embed/qms")
        assert page.status == 200
        assert f"frame-ancestors {SITE}" in page.headers["Content-Security-Policy"]
        assert "X-Frame-Options" not in page.headers
        console = await c.client.get("/")
        assert console.headers["X-Frame-Options"] == "DENY"
        assert "frame-ancestors 'none'" in console.headers["Content-Security-Policy"]
        assert (await c.client.get("/embed/missing")).status == 404


async def test_without_the_consoles_own_login_there_are_no_embedded_chats(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _setup(c)
        assert (await c.client.get("/embed/qms/info")).status == 404
        assert (await c.client.post("/embed/qms/handoffs")).status == 404
        unused = await c.client.get("/api/embeds/qms/handoffs/x", headers=c.headers(ALICE))
        assert unused.status == 404


EMBED = {
    "name": "qms",
    "title": "QMS Helpdesk",
    "agent": "messenger",
    "available_to": ["group:member"],
    "allowed_origins": [SITE],
}


async def test_administrators_add_edit_and_delete_embedded_chats(tmp_path) -> None:
    async with Console(tmp_path) as c:
        admin = c.headers(ALICE, write=True)
        created = await c.client.post("/api/embeds", json=EMBED, headers=admin)
        assert created.status == 201
        assert (await created.json())["path"] == "/embed/qms"
        stored = c.embeds.get("qms")
        assert stored is not None and stored.agent == "messenger"
        listed = await (await c.client.get("/api/embeds", headers=c.headers(ALICE))).json()
        assert listed["own_login"] is False and "messenger" in listed["agents"]
        assert "orchestrator" not in listed["agents"]
        assert (await c.client.post("/api/embeds", json=EMBED, headers=admin)).status == 409
        edited = await c.client.put(
            "/api/embeds/qms", json={**EMBED, "title": "QMS"}, headers=admin
        )
        assert edited.status == 200 and c.embeds.get("qms").title == "QMS"  # type: ignore[union-attr]
        assert (await c.client.delete("/api/embeds/qms", headers=admin)).status == 200
        assert c.embeds.get("qms") is None


async def test_a_bad_embedded_chat_is_refused(tmp_path) -> None:
    async with Console(tmp_path) as c:
        admin = c.headers(ALICE, write=True)
        for bad in [
            {"agent": "orchestrator"},
            {"agent": "ai-os-configurator"},
            {"agent": "nobody"},
            {"allowed_origins": ["*"]},
            {"name": "Bad Name"},
        ]:
            assert (
                await c.client.post("/api/embeds", json={**EMBED, **bad}, headers=admin)
            ).status == 400
        bob = c.headers("bob@example.com", write=True)
        assert (await c.client.post("/api/embeds", json=EMBED, headers=bob)).status == 403

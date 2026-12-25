import asyncio
from datetime import timedelta

from aios.config.web_auth_config import WebAuthConfig
from aios.entities.embeds.embed import Embed
from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.web.login.web_sessions import PLAIN_COOKIE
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
    assert "code" not in shown and shown["allowed_origins"] == [SITE]
    body = {"code": started["code"]}
    assert (await c.client.post(path, json=body, headers=W)).status == 200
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
        assert (await c.client.get("/api/conversations", headers=_bearer(token))).status == 401
        assert (
            await c.client.get("/embed/other/conversations", headers=_bearer(token))
        ).status == 401
        # The console's cookie is no way into a frame's routes either.
        await _sign_in(c, "bob")
        assert (await c.client.get("/embed/qms/conversations")).status == 401
        sessions = await (await c.client.get("/api/sessions")).json()
        assert len(sessions["sessions"]) == 2  # browsers only: the frame has a token
        assert [t.subject for t in c.api_tokens.of_user("bob")] == ["qms"]
        # Nor is the frame's token a way into the console as a cookie.
        c.client.session.cookie_jar.clear()
        c.client.session.cookie_jar.update_cookies({PLAIN_COOKIE: token})
        assert (await c.client.get("/api/me")).status == 403


async def test_a_handoff_is_collected_once_and_only_with_its_secret(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await _setup(c)
        started = await (await c.client.post("/embed/qms/handoffs")).json()
        path = f"/embed/qms/handoffs/{started['id']}"
        waiting = await c.client.get(path, headers={"X-Handoff-Secret": started["secret"]})
        assert waiting.status == 202
        assert (await c.client.get(path, headers={"X-Handoff-Secret": "wrong"})).status == 404
        await _sign_in(c, "bob")
        confirm = f"/api{path.replace('/embed/', '/embeds/', 1)}"
        body = {"code": started["code"]}
        assert (await c.client.post(confirm, json=body, headers=W)).status == 200
        # Confirmed once: a second confirmation finds nothing to confirm.
        assert (await c.client.post(confirm, json=body, headers=W)).status == 404
        c.client.session.cookie_jar.clear()
        assert (
            await c.client.get(path, headers={"X-Handoff-Secret": started["secret"]})
        ).status == 200
        assert (
            await c.client.get(path, headers={"X-Handoff-Secret": started["secret"]})
        ).status == 404


async def test_a_handoff_needs_the_code_the_frame_shows(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await _setup(c)
        started = await (await c.client.post("/embed/qms/handoffs")).json()
        await _sign_in(c, "bob")
        confirm = f"/api/embeds/qms/handoffs/{started['id']}"
        wrong = "0000" if started["code"] != "0000" else "1111"
        for _ in range(2):
            refused = await c.client.post(confirm, json={"code": wrong}, headers=W)
            assert refused.status == 403
        # A third wrong code ends the handoff: even the right one is too late now.
        assert (await c.client.post(confirm, json={"code": wrong}, headers=W)).status == 403
        late = await c.client.post(confirm, json={"code": started["code"]}, headers=W)
        assert late.status == 404


async def test_only_users_the_embed_and_its_agent_are_available_to_may_use_it(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await _setup(c, available_to=None)  # administrators only
        started = await (await c.client.post("/embed/qms/handoffs")).json()
        await _sign_in(c, "bob")
        refused = await c.client.post(
            f"/api/embeds/qms/handoffs/{started['id']}",
            json={"code": started["code"]},
            headers=W,
        )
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


async def _anonymous(c: Console) -> None:
    """A guest group with nothing but chat, a guest user in it, and an anonymous
    embed for them, saved through the console as an administrator would."""
    await c.world.groups.put(Group(id="guest", name="Guests", permissions={Permission.CHAT}))
    await c.world.users.put(User(id="guest", name="Guest", group_ids=["guest"]))
    await c.agent_world.update("messenger", available_to=["group:guest"])
    await _sign_in(c, "alice")
    saved = await c.client.post(
        "/api/embeds",
        json={
            **EMBED,
            "available_to": ["group:guest"],
            "access": "anonymous",
            "guest_user": "guest",
        },
        headers=W,
    )
    assert saved.status == 201, await saved.text()
    c.client.session.cookie_jar.clear()


async def _visit(c: Console) -> str:
    response = await c.client.post("/embed/qms/guest")
    assert response.status == 201
    return (await response.json())["token"]


async def test_an_anonymous_visitor_chats_as_the_guest_without_signing_in(tmp_path) -> None:
    engine = FakeEngine(reply="Hi")
    async with Console(tmp_path, engine=engine, auth=PICK) as c:
        await _anonymous(c)
        guest = c.world.users.get("guest")
        assert guest is not None and guest.has_account("embed", "qms")
        info = await (await c.client.get("/embed/qms/info")).json()
        assert info["access"] == "anonymous"
        assert (await c.client.post("/embed/qms/handoffs")).status == 409

        token = await _visit(c)
        started = await c.client.post(
            "/embed/qms/conversations", json={"text": "hello"}, headers=_bearer(token)
        )
        assert started.status == 201
        await _settle(c, engine, 1)
        request = engine.requests[0]
        assert request.user.id == "guest"
        assert request.conversation.context is not None
        assert request.conversation.context.visitor is not None
        # The guest's token is no way into the console.
        assert (await c.client.get("/api/conversations", headers=_bearer(token))).status == 401


async def test_anonymous_visitors_see_only_their_own_conversations(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await _anonymous(c)
        first, second = await _visit(c), await _visit(c)
        started = await c.client.post(
            "/embed/qms/conversations", json={"text": "mine"}, headers=_bearer(first)
        )
        cid = (await started.json())["id"]
        theirs = await (
            await c.client.get("/embed/qms/conversations", headers=_bearer(second))
        ).json()
        assert theirs["conversations"] == []
        path = f"/embed/qms/conversations/{cid}"
        assert (await c.client.get(path, headers=_bearer(second))).status == 404
        assert (await c.client.get(path, headers=_bearer(first))).status == 200


async def test_a_guest_user_with_more_than_chat_is_refused(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await _anonymous(c)
        token = await _visit(c)
        # A right more, given later: the guest's sessions stop working at once.
        await c.grant("guest", Permission.APPROVE)
        assert (
            await c.client.get("/embed/qms/conversations", headers=_bearer(token))
        ).status == 401
        assert (await c.client.post("/embed/qms/guest")).status == 403
        await _sign_in(c, "alice")
        refused = await c.client.put(
            "/api/embeds/qms",
            json={
                **EMBED,
                "available_to": ["group:guest"],
                "access": "anonymous",
                "guest_user": "guest",
            },
            headers=W,
        )
        assert refused.status == 400 and "approve" in await refused.text()


async def test_an_anonymous_embed_may_not_be_administrators_only(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await _anonymous(c)
        await _sign_in(c, "alice")
        refused = await c.client.put(
            "/api/embeds/qms",
            json={
                **EMBED,
                "available_to": None,  # administrators only: the guest is never one
                "access": "anonymous",
                "guest_user": "guest",
            },
            headers=W,
        )
        text = await refused.text()
        assert refused.status == 400
        # The message names the guest user and what to pick, not "available to you".
        assert "guest" in text.lower() and "Who may use it" in text


async def test_a_signed_in_embed_gives_no_guest_sessions(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await _setup(c)
        assert (await c.client.post("/embed/qms/guest")).status == 403


async def test_switching_back_to_signed_in_takes_the_guests_account(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await _anonymous(c)
        await _sign_in(c, "alice")
        await c.client.put("/api/embeds/qms", json=EMBED, headers=W)
        guest = c.world.users.get("guest")
        assert guest is not None and not guest.has_account("embed", "qms")


async def test_the_info_carries_the_look_and_only_its_sites_may_read_it(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await _setup(c, appearance={"accent": "teal", "button_label": "Fragen?"})
        own = await c.client.get("/embed/qms/info", headers={"Origin": SITE})
        assert own.headers["Access-Control-Allow-Origin"] == SITE
        assert (await own.json())["appearance"]["button_label"] == "Fragen?"
        # Open to anyone, so it does not tell which sites carry the chat.
        assert "allowed_origins" not in await own.json()
        assert SITE not in await own.text()
        other = await c.client.get("/embed/qms/info", headers={"Origin": "https://evil.com"})
        assert "Access-Control-Allow-Origin" not in other.headers
        console = await c.client.get("/api/login", headers={"Origin": SITE})
        assert "Access-Control-Allow-Origin" not in console.headers


async def test_an_anonymous_embed_keeps_only_so_many_visitors(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("aios.web.routes.embed_sign_in_routes.MAX_GUESTS", 2)
    async with Console(tmp_path, engine=FakeEngine(reply="Hi"), auth=PICK) as c:
        await _anonymous(c)
        tokens = []
        for _ in range(3):
            tokens.append(await _visit(c))
            c.world.clock.advance(timedelta(minutes=1))
        first, second, third = tokens
        assert len([t for t in c.api_token_store.all() if t.subject == "qms"]) == 2
        listed = [
            (await c.client.get("/embed/qms/conversations", headers=_bearer(t))).status
            for t in (first, second, third)
        ]
        assert listed == [401, 200, 200]


async def test_an_anonymous_embed_refusing_a_guest_says_why_in_the_log(tmp_path, caplog) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await _anonymous(c)
        await c.grant("guest", Permission.APPROVE_OWN)
        with caplog.at_level("WARNING"):
            assert (await c.client.post("/embed/qms/guest")).status == 403
        assert "approve_own" in caplog.text


async def test_an_embeds_costly_routes_are_counted_as_messages(tmp_path) -> None:
    from aios.web.rate.rate_limiter import MESSAGES

    async with Console(tmp_path, auth=PICK) as c:
        app = c.client.server.app  # type: ignore[attr-defined]
        routes = {(r.method, r.resource.canonical) for r in app.router.routes() if r.resource}
        embed = {m for m in MESSAGES if m[1].startswith("/embed/")}
        assert ("POST", "/embed/{id}/voice/transcriptions") in embed
        assert embed <= routes


async def test_anonymous_visitors_are_limited_per_address_as_well(tmp_path) -> None:
    from aios.config.rate_limit_config import RateLimitConfig

    limits = RateLimitConfig(visitor_messages_per_minute=2)
    async with Console(tmp_path, engine=FakeEngine(reply="Hi"), auth=PICK, rate_limits=limits) as c:
        await _anonymous(c)

        async def start(token: str, address: str) -> int:
            response = await c.client.post(
                "/embed/qms/conversations",
                json={"text": "hi"},
                headers={**_bearer(token), "X-Forwarded-For": address},
            )
            return response.status

        first, second = await _visit(c), await _visit(c)
        # One visitor past their address's limit; the guest user's own limit is not
        # reached, so a visitor from elsewhere still gets through.
        assert [await start(first, "198.51.100.1") for _ in range(3)] == [201, 201, 429]
        assert await start(second, "198.51.100.2") == 201
        # A new token from the same address does not reset it.
        assert await start(await _visit(c), "198.51.100.1") == 429

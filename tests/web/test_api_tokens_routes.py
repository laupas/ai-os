from datetime import timedelta

from aios.config.web_auth_config import WebAuthConfig
from aios.entities.tokens.token_kind import TokenKind
from aios.tokens.token_format import TokenFormat
from tests.web.console import Console

PICK = WebAuthConfig(mode="pick")
W = {"X-Aios": "1"}


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _sign_in(c: Console, user_id: str) -> None:
    c.client.session.cookie_jar.clear()
    await c.client.post("/api/login", json={"user_id": user_id}, headers=W)


async def _make(c: Console, user_id: str, **body: object) -> str:
    await _sign_in(c, user_id)
    response = await c.client.post("/api/tokens", json={"name": "script", **body}, headers=W)
    assert response.status == 201, await response.text()
    token = (await response.json())["token"]
    c.client.session.cookie_jar.clear()
    return token


async def test_an_api_token_is_shown_once_and_works_as_its_user(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        token = await _make(c, "bob", days=30)
        assert TokenFormat.kind_of(token) is TokenKind.API
        assert all(token not in t.model_dump_json() for t in c.api_token_store.all())

        read = await c.client.get("/api/me/appearance", headers=_bearer(token))
        assert read.status == 200
        # A program sends no CSRF header; the bearer header is the proof.
        saved = await c.client.put(
            "/api/me/language", json={"language": "de"}, headers=_bearer(token)
        )
        assert saved.status == 200

        await _sign_in(c, "bob")
        listed = await (await c.client.get("/api/tokens")).json()
        assert [r["name"] for r in listed["tokens"]] == ["script"]
        assert token not in str(listed)


async def test_a_read_only_token_only_reads(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        token = await _make(c, "bob", read_only=True)
        assert (await c.client.get("/api/me/appearance", headers=_bearer(token))).status == 200
        changed = await c.client.put(
            "/api/me/language", json={"language": "de"}, headers=_bearer(token)
        )
        assert changed.status == 403


async def test_an_administrator_s_token_never_administers(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        token = await _make(c, "alice")
        # Managing teams is not powerful, so the token reads people, never aios.yaml.
        settings = await c.client.get("/api/settings", headers=_bearer(token))
        assert (await settings.json())["config"] == ""
        assert (await c.client.get("/api/restart-needed", headers=_bearer(token))).status == 403
        assert (await c.client.get("/api/tokens?all=1", headers=_bearer(token))).status == 403
        assert (await c.client.get("/api/me/appearance", headers=_bearer(token))).status == 200


async def test_a_token_neither_makes_nor_ends_tokens(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        token = await _make(c, "bob")
        made = await c.client.post("/api/tokens", json={"name": "more"}, headers=_bearer(token))
        assert made.status == 403
        [entity] = c.api_tokens.of_user("bob")
        ended = await c.client.delete(f"/api/tokens/{entity.id[:16]}", headers=_bearer(token))
        assert ended.status == 403


async def test_a_wrong_ended_or_expired_token_is_refused_whatever_the_cookie(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        token = await _make(c, "bob", days=30)
        await _sign_in(c, "bob")  # a valid cookie beside it does not count
        assert (
            await c.client.get("/api/me/appearance", headers=_bearer("aios_api_wrong"))
        ).status == 401
        _, trigger = await c.api_tokens.issue(TokenKind.TRIGGER, user_id="bob", subject="x")
        assert (await c.client.get("/api/me/appearance", headers=_bearer(trigger))).status == 401

        c.world.clock.advance(timedelta(days=31))
        assert (await c.client.get("/api/me/appearance", headers=_bearer(token))).status == 401

        fresh = await _make(c, "bob")
        await _sign_in(c, "bob")
        [entity] = [t for t in c.api_tokens.of_user("bob") if t.kind is TokenKind.API]
        assert (await c.client.delete(f"/api/tokens/{entity.id[:16]}", headers=W)).status == 200
        assert (await c.client.get("/api/me/appearance", headers=_bearer(fresh))).status == 401


async def test_an_administrator_sees_every_token_with_its_user(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await _make(c, "bob")
        await c.api_tokens.issue(TokenKind.RUNNER, subject="mac", name="runner mac")
        await c.api_tokens.issue(
            TokenKind.EMBED, user_id="guest", subject="qms", mode="embed-guest"
        )
        await _sign_in(c, "bob")
        assert (await c.client.get("/api/tokens?all=1")).status == 403

        await _sign_in(c, "alice")
        rows = (await (await c.client.get("/api/tokens?all=1")).json())["tokens"]
        assert sorted((r["kind"], r["user"]) for r in rows) == [("api", "Bob"), ("run", None)]
        runner = next(r for r in rows if r["kind"] == "run")
        assert (await c.client.delete(f"/api/tokens/{runner['id']}?all=1", headers=W)).status == 200
        assert c.api_tokens.of_subject(TokenKind.RUNNER, "mac") == []


async def test_an_administrator_makes_a_token_for_someone_else(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await _sign_in(c, "alice")
        made_response = await c.client.post(
            "/api/tokens", json={"name": "script", "user_id": "bob"}, headers=W
        )
        assert made_response.status == 201, await made_response.text()
        token = (await made_response.json())["token"]
        c.client.session.cookie_jar.clear()
        [made] = c.api_tokens.of_user("bob")
        assert made.created_by == "alice" and c.api_tokens.of_user("alice") == []
        # It carries Bob's rights, not Alice's.
        assert (await c.client.get("/api/settings", headers=_bearer(token))).status == 403
        assert (await c.client.get("/api/me/appearance", headers=_bearer(token))).status == 200

        await _sign_in(c, "bob")
        [row] = (await (await c.client.get("/api/tokens")).json())["tokens"]
        assert row["made_by"] == "Alice"

        await _sign_in(c, "alice")
        body = {"name": "x", "user_id": "nobody"}
        assert (await c.client.post("/api/tokens", json=body, headers=W)).status == 404
        # An MCP token only for someone with the mcp right.
        body = {"name": "x", "kind": "mcp", "user_id": "bob"}
        assert (await c.client.post("/api/tokens", json=body, headers=W)).status == 403


async def test_only_an_administrator_makes_a_token_for_someone_else(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await _sign_in(c, "bob")
        body = {"name": "x", "user_id": "alice"}
        assert (await c.client.post("/api/tokens", json=body, headers=W)).status == 403
        assert c.api_tokens.of_user("alice") == []

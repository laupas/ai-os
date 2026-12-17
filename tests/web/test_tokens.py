from aiohttp import web
from aiohttp.test_utils import make_mocked_request

from aios.config.web_auth_config import WebAuthConfig
from aios.entities.tokens.token_kind import TokenKind
from aios.web.login.web_sessions import COOKIE, PLAIN_COOKIE, WebSessions
from aios.web.public_address import PublicAddress
from tests.web.console import Console

PICK = WebAuthConfig(mode="pick")
W = {"X-Aios": "1"}


async def _sign_in(c: Console, user_id: str) -> None:
    c.client.session.cookie_jar.clear()
    await c.client.post("/api/login", json={"user_id": user_id}, headers=W)


async def test_a_user_sees_and_ends_their_own_tokens_never_the_token_itself(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        _, frame = await c.api_tokens.issue(
            TokenKind.EMBED, user_id="bob", subject="qms", name="embedded chat qms"
        )
        _, hook = await c.api_tokens.issue(TokenKind.TRIGGER, user_id="bob", subject="nightly")
        await c.api_tokens.issue(TokenKind.MCP, user_id="alice")
        await _sign_in(c, "bob")

        response = await c.client.get("/api/tokens")
        text = await response.text()
        rows = (await response.json())["tokens"]

        assert sorted(r["kind"] for r in rows) == ["emb", "trg"]
        assert frame not in text and hook not in text
        assert all(t.id not in text for t in c.api_token_store.all())  # not even the hash
        first = next(r for r in rows if r["kind"] == "emb")
        ended = await c.client.delete(f"/api/tokens/{first['id']}", headers=W)
        assert ended.status == 200
        assert c.api_tokens.read(frame, TokenKind.EMBED) is None
        assert c.api_tokens.read(hook, TokenKind.TRIGGER) is not None


async def test_only_an_administrator_sees_or_ends_someone_else_s(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        entity, token = await c.api_tokens.issue(TokenKind.MCP, user_id="alice")
        public = entity.id[:16]
        await _sign_in(c, "bob")
        assert (await c.client.get("/api/tokens?user=alice")).status == 403
        assert (await c.client.delete(f"/api/tokens/{public}", headers=W)).status == 404
        assert (await c.client.delete(f"/api/tokens/{public}?user=alice", headers=W)).status == 403
        assert c.api_tokens.read(token, TokenKind.MCP) is not None

        await _sign_in(c, "alice")
        await c.api_tokens.issue(TokenKind.EMBED, user_id="bob", subject="qms")
        listed = await (await c.client.get("/api/tokens?user=bob")).json()
        assert [r["kind"] for r in listed["tokens"]] == ["emb"]


async def test_deleting_a_user_ends_their_tokens(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        _, token = await c.api_tokens.issue(TokenKind.MCP, user_id="bob")
        await _sign_in(c, "alice")
        assert (await c.client.delete("/api/settings/users/bob", headers=W)).status == 200
        assert c.api_tokens.read(token, TokenKind.MCP) is None
        assert c.api_tokens.of_user("bob") == []


def _request(cookies: dict[str, str]) -> web.Request:
    header = "; ".join(f"{k}={v}" for k, v in cookies.items())
    return make_mocked_request("GET", "/", headers={"Cookie": header})


def test_over_https_the_session_cookie_is_host_only_and_a_plain_one_is_ignored() -> None:
    secure = WebSessions(None, None, public=PublicAddress("https://ai-os.example.com"))  # type: ignore[arg-type]
    assert COOKIE.startswith("__Host-")
    assert secure.token_of(_request({COOKIE: "mine"})) == "mine"
    # A sibling host can set a cookie for the whole domain, but not a `__Host-` one.
    assert secure.token_of(_request({PLAIN_COOKIE: "planted"})) is None
    assert secure.token_of(_request({PLAIN_COOKIE: "planted", COOKIE: "mine"})) == "mine"

    response = web.Response()
    WebSessions.set_cookie(response, "t", 1, secure=True)
    morsel = response.cookies[COOKIE]
    assert morsel["secure"] and morsel["path"] == "/" and not morsel["domain"]
    assert morsel["httponly"]


def test_over_plain_http_the_plain_cookie_is_used() -> None:
    local = WebSessions(None, None, public=PublicAddress("http://localhost:8080"))  # type: ignore[arg-type]
    assert local.token_of(_request({PLAIN_COOKIE: "mine"})) == "mine"
    response = web.Response()
    WebSessions.set_cookie(response, "t", 1, secure=False)
    assert PLAIN_COOKIE in response.cookies and COOKIE not in response.cookies


async def test_an_embedded_chat_s_session_from_before_tokens_never_opens_the_console(
    tmp_path,
) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        token = await c.sessions.issue("bob", "pick", "", 1)
        [stored] = c.web_sessions.all()
        await c.web_sessions.put(stored.model_copy(update={"embed": "qms"}))
        c.client.session.cookie_jar.update_cookies({PLAIN_COOKIE: token})
        assert (await c.client.get("/api/conversations")).status == 403
        await c.sessions.issue("alice", "pick", "", 1)  # pruned on the way
        assert all(s.embed is None for s in c.web_sessions.all())

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from mcp import ClientSession

from aios.config.web_auth_config import WebAuthConfig
from aios.connectors.connector_client_opener import ConnectorClientOpener
from aios.engine.turn_request import TurnRequest
from aios.entities.tokens.token_kind import TokenKind
from aios.entities.users.permission import Permission
from aios.tokens.token_format import TokenFormat
from tests.fakes.fake_engine import FakeEngine
from tests.web.console import ALICE, Console

PICK = WebAuthConfig(mode="pick")
W = {"X-Aios": "1"}


async def _token(c: Console, user_id: str = "bob", kind: TokenKind = TokenKind.MCP) -> str:
    """A token of `user_id`; Bob's group (members) gets the mcp right for it."""
    if user_id == "bob":
        await c.grant("member", Permission.CHAT, Permission.MCP)
    _, token = await c.api_tokens.issue(kind, user_id=user_id, name="client")
    return token


@asynccontextmanager
async def _client(c: Console, token: str) -> AsyncIterator[ClientSession]:
    config = {
        "type": "http",
        "url": str(c.client.make_url("/mcp")),
        "headers": {"Authorization": f"Bearer {token}"},
    }
    async with ConnectorClientOpener().open(config) as session:
        yield session


def _text(result) -> str:  # type: ignore[no-untyped-def]
    return "\n".join(part.text for part in result.content)


async def test_only_an_mcp_token_opens_mcp(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        refused = await c.client.post("/mcp", json={})
        assert refused.status == 401 and refused.headers["WWW-Authenticate"] == "Bearer"
        # Not the console's cookie, not an API token, not a made-up one.
        await c.client.post("/api/login", json={"user_id": "bob"}, headers=W)
        assert (await c.client.post("/mcp", json={}, headers=W)).status == 401
        api = await _token(c, kind=TokenKind.API)
        for token in (api, "aios_mcp_wrong"):
            headers = {"Authorization": f"Bearer {token}"}
            assert (await c.client.post("/mcp", json={}, headers=headers)).status == 401
        # And an MCP token is no way into the console's API.
        mcp = await _token(c)
        c.client.session.cookie_jar.clear()
        headers = {"Authorization": f"Bearer {mcp}"}
        assert (await c.client.get("/api/conversations", headers=headers)).status == 401


async def test_ask_runs_a_turn_as_the_token_s_user_and_continues_it(tmp_path) -> None:
    engine = FakeEngine(reply="Hello Bob")
    async with Console(tmp_path, engine=engine, auth=PICK) as c:
        async with _client(c, await _token(c)) as session:
            names = [t.name for t in (await session.list_tools()).tools]
            assert names == ["ask", "list_agents", "read_conversation"]

            first = await session.call_tool("ask", {"message": "Who am I?"})
            assert not first.is_error and "Hello Bob" in _text(first)
            conversation_id = first.structured_content["conversation_id"]

            again = await session.call_tool(
                "ask", {"message": "And again?", "conversation_id": conversation_id}
            )
            assert again.structured_content["conversation_id"] == conversation_id

        conversation = c.world.conversations.get(conversation_id)
        assert conversation is not None and "bob" in conversation.participants
        assert [b.channel for b in conversation.bindings] == ["web"]
        assert conversation.via == "mcp"
        assert [r.text for r in engine.requests][-2:] == ["Who am I?", "And again?"]
        # It is an ordinary web conversation of Bob's, seen in the console.
        await c.client.post("/api/login", json={"user_id": "bob"}, headers=W)
        listed = await (await c.client.get("/api/conversations")).json()
        row = next(r for r in listed["conversations"] if r["id"] == conversation_id)
        assert row["channels"] == ["mcp", "web"]


async def test_another_user_s_conversation_is_not_there(tmp_path) -> None:
    async with Console(tmp_path, engine=FakeEngine(reply="secret"), auth=PICK) as c:
        async with _client(c, await _token(c, "alice")) as session:
            mine = await session.call_tool("ask", {"message": "hi"})
            alices = mine.structured_content["conversation_id"]
        async with _client(c, await _token(c, "bob")) as session:
            read = await session.call_tool("read_conversation", {"conversation_id": alices})
            assert read.is_error and "no such conversation" in _text(read)
            write = await session.call_tool(
                "ask", {"message": "and you?", "conversation_id": alices}
            )
            assert write.is_error


async def test_list_agents_offers_the_orchestrator(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        async with _client(c, await _token(c)) as session:
            listed = await session.call_tool("list_agents", {})
            names = [a["name"] for a in listed.structured_content["agents"]]
            assert names[0] == "orchestrator"
            unknown = await session.call_tool("ask", {"message": "x", "agent": "no-such-agent"})
            assert unknown.is_error


async def test_a_slow_turn_answers_that_it_runs_and_is_read_later(tmp_path) -> None:
    release = asyncio.Event()

    async def slow(_: TurnRequest) -> None:
        await release.wait()

    engine = FakeEngine(reply="done at last", behaviour=slow)
    async with Console(tmp_path, engine=engine, auth=PICK, mcp_wait_seconds=0.3) as c:
        async with _client(c, await _token(c)) as session:
            waiting = await session.call_tool("ask", {"message": "take your time"})
            assert not waiting.is_error and waiting.structured_content["running"] is True
            conversation_id = waiting.structured_content["conversation_id"]

            release.set()
            for _ in range(50):
                read = await session.call_tool(
                    "read_conversation", {"conversation_id": conversation_id}
                )
                if "done at last" in _text(read):
                    break
                await asyncio.sleep(0.05)
            assert "done at last" in _text(read)


async def test_an_mcp_token_is_made_in_the_console_and_never_read_only(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await c.grant("member", Permission.CHAT, Permission.MCP)
        await c.client.post("/api/login", json={"user_id": "bob"}, headers=W)
        made = await c.client.post(
            "/api/tokens", json={"kind": "mcp", "name": "Claude Code", "read_only": True}, headers=W
        )
        assert made.status == 201
        body = await made.json()
        assert TokenFormat.kind_of(body["token"]) is TokenKind.MCP
        assert body["kind"] == "mcp" and body["read_only"] is False


async def test_a_long_turn_keeps_the_connection_alive_until_its_reply(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr("aios.web.mcp.mcp_wait.KEEPALIVE_SECONDS", 0.05)

    async def thinking(_: TurnRequest) -> None:
        await asyncio.sleep(0.4)

    engine = FakeEngine(reply="thought it through", behaviour=thinking)
    async with Console(tmp_path, engine=engine, auth=PICK) as c:
        async with _client(c, await _token(c)) as session:
            answer = await session.call_tool("ask", {"message": "think hard"})
            assert not answer.is_error and "thought it through" in _text(answer)


async def test_the_mcp_right_is_needed_to_make_or_use_an_mcp_token(tmp_path) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        token = await _token(c, "bob")
        headers = {"Authorization": f"Bearer {token}"}
        assert (await c.client.post("/mcp", json={}, headers=headers)).status != 403
        member = c.world.groups.get("member")
        assert member is not None  # the mcp right taken away again
        await c.world.groups.put(member.model_copy(update={"permissions": {Permission.CHAT}}))
        assert (await c.client.post("/mcp", json={}, headers=headers)).status == 403
        await c.client.post("/api/login", json={"user_id": "bob"}, headers=W)
        made = await c.client.post("/api/tokens", json={"kind": "mcp", "name": "x"}, headers=W)
        assert made.status == 403


async def test_a_group_s_mcp_tools_are_saved_with_the_group(tmp_path) -> None:
    async with Console(tmp_path) as c:
        body = {
            "id": "member",
            "name": "Members",
            "permissions": ["chat", "mcp"],
            "mcp_tools": {"google-gmail": ["*"], "homey": ["list_devices"]},
        }
        saved = await c.client.put(
            "/api/settings/groups/member",
            json={"text": json.dumps(body)},
            headers=c.headers(ALICE, write=True),
        )
        assert saved.status == 200, await saved.text()
        member = c.world.groups.get("member")
        assert member is not None
        assert member.mcp_tools == {"google-gmail": ["*"], "homey": ["list_devices"]}

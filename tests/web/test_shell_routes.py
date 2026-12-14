import asyncio

import aiohttp

from tests.web.console import ALICE, BOB, Console


async def _switch(c: Console, on: bool) -> None:
    body = {"value": {"enabled": True} if on else None}
    response = await c.client.put(
        "/api/settings/sections/shell", json=body, headers=c.headers(ALICE, write=True)
    )
    assert response.status == 200


def _origin(c: Console) -> str:
    return f"http://{c.client.host}:{c.client.port}"


async def _until(ws: aiohttp.ClientWebSocketResponse, text: str) -> str:
    seen = ""
    while text not in seen:
        message = await asyncio.wait_for(ws.receive(), 10)
        assert message.type == aiohttp.WSMsgType.BINARY, message
        seen += message.data.decode(errors="replace")
    return seen


async def test_the_shell_is_off_until_switched_on(tmp_path) -> None:
    async with Console(tmp_path) as c:
        headers = {**c.headers(ALICE), "Origin": _origin(c)}
        assert (await c.client.get("/api/shell", headers=headers)).status == 404
        await _switch(c, True)
        await _switch(c, False)
        assert (await c.client.get("/api/shell", headers=headers)).status == 404


async def test_only_administrators_from_the_console_itself(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _switch(c, True)
        bob = {**c.headers(BOB), "Origin": _origin(c)}
        assert (await c.client.get("/api/shell", headers=bob)).status == 403
        elsewhere = {**c.headers(ALICE), "Origin": "https://evil.example"}
        assert (await c.client.get("/api/shell", headers=elsewhere)).status == 403
        assert (await c.client.get("/api/shell", headers=c.headers(ALICE))).status == 403


async def test_a_session_runs_commands_and_is_audited(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AIOS_SECRETS_KEY", "not-for-the-shell")
    async with Console(tmp_path) as c:
        await _switch(c, True)
        headers = {**c.headers(ALICE), "Origin": _origin(c)}
        async with c.client.ws_connect("/api/shell?cols=100&rows=30", headers=headers) as ws:
            await ws.send_str('{"cols": 120, "rows": 40}')
            await ws.send_bytes(b"echo $((6*7)) $(stty size) ${AIOS_SECRETS_KEY:-unset}\n")
            out = await _until(ws, "42 40 120 unset")
            assert "not-for-the-shell" not in out
            await ws.send_bytes(b"exit\n")
            while (await asyncio.wait_for(ws.receive(), 10)).type == aiohttp.WSMsgType.BINARY:
                pass
        for _ in range(50):
            entries = await c.shell_trail.entries()
            if len(entries) == 2:
                break
            await asyncio.sleep(0.05)
        assert [e.item for e in entries] == ["session closed", "session opened"]
        assert {e.area for e in entries} == {"shell"}


async def test_a_request_that_is_no_websocket_is_refused_plainly(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _switch(c, True)
        headers = {**c.headers(ALICE), "Origin": _origin(c)}
        response = await c.client.get("/api/shell", headers=headers)
        assert response.status == 400

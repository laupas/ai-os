from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from aios.config.web_auth_config import WebAuthConfig
from aios.config.web_config import WebConfig
from tests.web.console import ALICE, BOB, PUBLIC_URL, Console
from tests.web.fake_authenticator import FakeAuthenticator

W = {"X-Aios": "1"}
PASSKEY = WebAuthConfig(logins=["passkey"])
WITH_CODE = WebAuthConfig(logins=["passkey", "code"])
"""Bob signs in with a chat code first, to add his passkey."""
RP_ID = "ai-os.example.com"


async def _me(c: Console) -> int:
    return (await c.client.get("/api/conversations")).status


async def _add(c: Console, headers: dict[str, str], name: str = "MacBook") -> FakeAuthenticator:
    device = FakeAuthenticator(PUBLIC_URL, RP_ID)
    options = await (await c.client.post("/api/me/passkeys/options", headers=headers)).json()
    assert options["authenticatorSelection"]["userVerification"] == "required"
    added = await c.client.post(
        "/api/me/passkeys",
        json={"name": name, "credential": device.create(options)},
        headers=headers,
    )
    assert added.status == 200, await added.text()
    return device


async def _by_code(c: Console) -> dict[str, str]:
    """Signs Bob in with a chat code; the headers his browser sends from then on."""
    await c.client.post("/api/login", json={"mode": "code", "username": "bob"}, headers=W)
    code = c.signal.sent[-1][1].split(": ")[1].split()[0]
    body = {"mode": "code", "username": "bob", "code": code}
    assert (await c.client.post("/api/login", json=body, headers=W)).status == 200
    return W


async def _challenge(c: Console) -> dict[str, Any]:
    r = await c.client.post("/api/login", json={"mode": "passkey"}, headers=W)
    assert r.status == 202
    return await r.json()


async def _answer(c: Console, ticket: str, credential: dict[str, Any]) -> int:
    body = {"mode": "passkey", "ticket": ticket, "credential": credential}
    return (await c.client.post("/api/login", json=body, headers=W)).status


def test_passkeys_need_the_consoles_https_address() -> None:
    with pytest.raises(ValidationError, match="public_url"):
        WebConfig(auth=PASSKEY)
    with pytest.raises(ValidationError, match="public_url"):
        WebConfig(auth=PASSKEY, public_url="http://ai-os.example.com")
    WebConfig(auth=PASSKEY, public_url=PUBLIC_URL)


async def test_anyone_signed_in_adds_a_passkey_and_hears_of_it_on_chat(tmp_path) -> None:
    async with Console(tmp_path) as c:
        b = c.headers(BOB, write=True)
        await _add(c, b, "iPhone")
        listed = await (await c.client.get("/api/me/passkeys", headers=b)).json()
        assert listed["available"] and [p["name"] for p in listed["passkeys"]] == ["iPhone"]
        assert "iPhone" in c.signal.sent[-1][1] and "passkey" in c.signal.sent[-1][1]
        # Only the public key is kept.
        [stored] = c.passkeys.of_user("bob")
        assert stored.public_key and "private" not in stored.model_dump_json()


async def test_a_passkey_signs_its_owner_in_and_a_challenge_works_once(tmp_path) -> None:
    async with Console(tmp_path, auth=WITH_CODE) as c:
        device = await _add(c, await _by_code(c))
        await c.client.post("/api/logout", headers=W)
        page = await (await c.client.get("/api/login")).json()
        assert [x["mode"] for x in page["logins"]] == ["passkey", "code"]
        first = await _challenge(c)
        assert first["options"]["userVerification"] == "required"
        answer = device.get(first["options"])
        assert await _answer(c, first["ticket"], answer) == 200
        assert await _me(c) == 200
        await c.client.post("/api/logout", headers=W)
        assert await _answer(c, first["ticket"], answer) == 401  # used up
        assert await _me(c) == 403
        assert c.passkeys.of_user("bob")[0].last_used_at is not None


async def test_a_wrong_site_an_unknown_key_or_no_verification_is_refused(tmp_path) -> None:
    async with Console(tmp_path, auth=WITH_CODE) as c:
        device = await _add(c, await _by_code(c))
        await c.client.post("/api/logout", headers=W)
        step = await _challenge(c)
        assert (
            await _answer(c, step["ticket"], device.get(step["options"], "https://evil.example"))
            == 401
        )
        stranger = FakeAuthenticator(PUBLIC_URL, RP_ID)
        stranger.user_handle = b"bob"
        step = await _challenge(c)
        assert await _answer(c, step["ticket"], stranger.get(step["options"])) == 401
        device.verified = False
        step = await _challenge(c)
        assert await _answer(c, step["ticket"], device.get(step["options"])) == 401
        assert await _me(c) == 403


async def test_removing_a_passkey_ends_what_it_signed_in(tmp_path) -> None:
    async with Console(tmp_path, auth=WITH_CODE) as c:
        device = await _add(c, await _by_code(c))
        await c.client.post("/api/logout", headers=W)
        step = await _challenge(c)
        assert await _answer(c, step["ticket"], device.get(step["options"])) == 200
        [passkey] = c.passkeys.of_user("bob")
        assert (await c.client.delete(f"/api/me/passkeys/{passkey.id}", headers=W)).status == 200
        assert await _me(c) == 403


async def test_a_passkey_login_is_saved_only_once_you_have_a_passkey(tmp_path) -> None:
    async with Console(tmp_path) as c:
        h = c.headers(ALICE, write=True)
        body = {"auth": {"logins": ["passkey"]}, "public_url": PUBLIC_URL}
        refused = await c.client.put("/api/settings/web-auth", json=body, headers=h)
        assert refused.status == 409 and "no passkey" in await refused.text()
        await _add(c, h)
        assert (await c.client.put("/api/settings/web-auth", json=body, headers=h)).status == 200
        assert yaml.safe_load(c.config_file.read_text())["web"]["auth"] == {"logins": ["passkey"]}


async def test_user_managers_remove_someones_passkeys(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _add(c, c.headers(BOB, write=True))
        a, b = c.headers(ALICE, write=True), c.headers(BOB, write=True)
        listed = await (await c.client.get("/api/passwords", headers=a)).json()
        assert listed["passkey_users"] == ["bob"]
        assert (await c.client.delete("/api/passwords/bob/passkeys", headers=b)).status == 403
        assert (await c.client.delete("/api/passwords/bob/passkeys", headers=a)).status == 200
        assert not c.passkeys.has("bob")

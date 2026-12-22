from datetime import timedelta

import pytest
import yaml
from pydantic import ValidationError

from aios.config.web_auth_config import WebAuthConfig
from aios.web.login.totp import Totp
from aios.web.login.web_sessions import PLAIN_COOKIE as COOKIE
from tests.web.console import ALICE, BOB, Console

W = {"X-Aios": "1"}
SSO = {"kind": "oidc", "client_id": "c", "issuer": "https://auth.example.com"}
BOTH = WebAuthConfig(logins=["password", "code"], password={"second_factor": "none"})
TWO_STEP = WebAuthConfig(logins=["password"])
APP_ONLY = WebAuthConfig(logins=["password"], password={"second_factor": "totp"})


async def _me(c: Console) -> int:
    return (await c.client.get("/api/conversations")).status


async def _post(c: Console, body: dict) -> tuple[int, dict]:  # type: ignore[type-arg]
    r = await c.client.post("/api/login", json=body, headers=W)
    return r.status, (await r.json() if r.status in (200, 202) else {"text": await r.text()})


def _now_code(c: Console, secret: str, steps: int = 0) -> str:
    return Totp.code(secret, Totp.step_at(c.world.clock.now()) + steps)


def _chat_code(c: Console) -> str:
    return c.signal.sent[-1][1].split(": ")[1].split()[0]


# Configuration


def test_own_logins_combine_and_keep_their_order() -> None:
    assert BOTH.own_logins() == ["password", "code"]
    auth = WebAuthConfig(mode="sso", logins=["code", "sso"], providers=[SSO])
    assert auth.own_logins() == ["sso", "code"]


@pytest.mark.parametrize("mode", ["pick", "dev", "cloudflare", "jwt", "header"])
def test_pick_dev_and_proxies_stand_alone(mode: str) -> None:
    with pytest.raises(ValidationError, match="stands alone"):
        WebAuthConfig(mode=mode, logins=["password"])  # type: ignore[arg-type]


def test_a_login_is_needed_and_sso_needs_providers() -> None:
    with pytest.raises(ValidationError, match="needs a login"):
        WebAuthConfig()
    with pytest.raises(ValidationError, match="providers"):
        WebAuthConfig(logins=["password", "sso"])


# Several logins side by side


async def test_the_login_page_lists_every_login_offered(tmp_path) -> None:
    async with Console(tmp_path, auth=BOTH) as c:
        page = await (await c.client.get("/api/login")).json()
        assert [x["mode"] for x in page["logins"]] == ["password", "code"]


async def test_each_login_signs_in_by_its_mode(tmp_path) -> None:
    async with Console(tmp_path, auth=BOTH) as c:
        await c.passwords.set("bob", "correct horse", ALICE)
        body = {"username": "bob", "password": "correct horse"}
        assert (await _post(c, body))[0] == 401  # which login, with two offered?
        assert (await _post(c, {"mode": "password", **body}))[0] == 200
        assert await _me(c) == 200
        await c.client.post("/api/logout", headers=W)
        assert (await _post(c, {"mode": "code", "username": "bob"}))[0] == 202
        assert (await _post(c, {"mode": "code", "username": "bob", "code": _chat_code(c)}))[
            0
        ] == 200
        assert await _me(c) == 200
        assert (await _post(c, {"mode": "pick", "user_id": "bob"}))[0] == 401


async def test_a_session_counts_only_while_its_login_is_offered(tmp_path) -> None:
    async with Console(tmp_path, auth=BOTH) as c:
        token = await c.sessions.issue("bob", "code", "", 1)
        c.client.session.cookie_jar.update_cookies({COOKIE: token})
        assert await _me(c) == 200
    (tmp_path / "2").mkdir()
    async with Console(tmp_path / "2", auth=TWO_STEP) as c:
        token = await c.sessions.issue("bob", "code", "", 1)
        c.client.session.cookie_jar.update_cookies({COOKIE: token})
        assert await _me(c) == 403


async def test_settings_save_combined_logins_only_if_you_could_sign_in(tmp_path) -> None:
    async with Console(tmp_path) as c:
        h = c.headers(ALICE, write=True)
        body = {"auth": {"logins": ["password", "code"]}}
        # Alice has no password, but her chat can get a code: one way is enough.
        assert (await c.client.put("/api/settings/web-auth", json=body, headers=h)).status == 200
        saved = yaml.safe_load(c.config_file.read_text())["web"]["auth"]
        assert saved == {"logins": ["password", "code"]}
        alone = {"auth": {"mode": "pick", "logins": ["code"]}}
        assert (await c.client.put("/api/settings/web-auth", json=alone, headers=h)).status == 400


# The password's second step


async def test_the_second_step_can_be_a_code_sent_to_the_chat(tmp_path) -> None:
    async with Console(tmp_path, auth=TWO_STEP) as c:
        await c.passwords.set("bob", "correct horse", ALICE)
        status, first = await _post(c, {"username": "bob", "password": "correct horse"})
        assert status == 202 and first["methods"] == ["chat"]
        assert await _me(c) == 403
        ticket = first["ticket"]
        assert (await _post(c, {"ticket": ticket, "method": "totp", "code": "123456"}))[0] == 401
        status, sent = await _post(c, {"ticket": ticket, "method": "chat"})
        assert status == 202 and sent["sent"]
        status, _ = await _post(c, {"ticket": ticket, "method": "chat", "code": _chat_code(c)})
        assert status == 200 and await _me(c) == 200
        # A ticket is used up.
        assert (await _post(c, {"ticket": ticket, "method": "chat", "code": "1"}))[0] == 401


async def test_without_an_app_the_app_is_set_up_while_signing_in(tmp_path) -> None:
    async with Console(tmp_path, auth=APP_ONLY) as c:
        await c.passwords.set("bob", "correct horse", ALICE)
        status, first = await _post(c, {"username": "bob", "password": "correct horse"})
        assert status == 202 and first["methods"] == ["enroll"]
        enroll = first["enroll"]
        assert enroll["uri"].startswith("otpauth://totp/") and enroll["qr"].startswith("data:")
        ticket, secret = first["ticket"], enroll["secret"]
        wrong = _now_code(c, secret, 5)
        assert (await _post(c, {"ticket": ticket, "method": "enroll", "code": wrong}))[0] == 401
        code = _now_code(c, secret)
        status, shown = await _post(c, {"ticket": ticket, "method": "enroll", "code": code})
        assert status == 202 and len(shown["recovery_codes"]) == 10
        assert await _me(c) == 403
        assert (await _post(c, {"ticket": ticket, "method": "done"}))[0] == 200
        assert await _me(c) == 200 and c.totps.has("bob")
        assert all(secret not in str(t) for t in c.totps._totps.all())  # encrypted at rest

        await c.client.post("/api/logout", headers=W)
        status, again = await _post(c, {"username": "bob", "password": "correct horse"})
        assert again["methods"] == ["totp", "recovery"]
        # The code that set the app up does not count a second time.
        step = {"ticket": again["ticket"], "method": "totp", "code": code}
        assert (await _post(c, step))[0] == 401
        c.world.clock.advance(timedelta(seconds=30))
        step["code"] = _now_code(c, secret)
        assert (await _post(c, step))[0] == 200


async def test_a_recovery_code_signs_in_once(tmp_path) -> None:
    async with Console(tmp_path, auth=APP_ONLY) as c:
        await c.passwords.set("bob", "correct horse", ALICE)
        secret = c.totps.begin("bob")
        [first, *_] = await c.totps.finish("bob", _now_code(c, secret)) or []
        for expected in (200, 401):
            await c.client.post("/api/logout", headers=W)
            _, step = await _post(c, {"username": "bob", "password": "correct horse"})
            body = {"ticket": step["ticket"], "method": "recovery", "code": first.upper()}
            assert (await _post(c, body))[0] == expected
        assert c.totps.recovery_left("bob") == 9


async def test_a_known_password_buys_no_endless_guesses(tmp_path) -> None:
    async with Console(tmp_path, auth=APP_ONLY) as c:
        await c.passwords.set("bob", "correct horse", ALICE)
        secret = c.totps.begin("bob")
        await c.totps.finish("bob", _now_code(c, secret))
        refused = ""
        for _ in range(4):
            status, step = await _post(c, {"username": "bob", "password": "correct horse"})
            if status != 202:
                refused = step["text"]
                break
            for _ in range(2):
                await _post(c, {"ticket": step["ticket"], "method": "totp", "code": "000000"})
        assert "too many" in refused


async def test_without_a_second_factor_the_password_is_enough(tmp_path) -> None:
    async with Console(tmp_path, auth=BOTH) as c:
        await c.passwords.set("bob", "correct horse", ALICE)
        body = {"mode": "password", "username": "bob", "password": "correct horse"}
        assert (await _post(c, body))[0] == 200


# One's own app, and someone else's


async def test_one_sets_up_and_removes_ones_own_app_with_a_code_from_it(tmp_path) -> None:
    async with Console(tmp_path) as c:
        b = c.headers(BOB, write=True)
        assert (await (await c.client.get("/api/me/totp", headers=b)).json())["enabled"] is False
        started = await (await c.client.post("/api/me/totp/start", json={}, headers=b)).json()
        secret = started["secret"]
        bad = await c.client.post("/api/me/totp/confirm", json={"code": "000000"}, headers=b)
        assert bad.status == 403
        ok = await c.client.post(
            "/api/me/totp/confirm", json={"code": _now_code(c, secret)}, headers=b
        )
        assert ok.status == 200 and len((await ok.json())["recovery_codes"]) == 10
        # Replacing or removing it needs a code from it.
        assert (await c.client.post("/api/me/totp/start", json={}, headers=b)).status == 403
        assert (await c.client.delete("/api/me/totp", json={}, headers=b)).status == 403
        c.world.clock.advance(timedelta(seconds=30))
        removed = await c.client.delete(
            "/api/me/totp", json={"code": _now_code(c, secret)}, headers=b
        )
        assert removed.status == 200 and not c.totps.has("bob")


async def test_user_managers_remove_someones_app_like_a_password(tmp_path) -> None:
    async with Console(tmp_path) as c:
        secret = c.totps.begin("bob")
        await c.totps.finish("bob", _now_code(c, secret))
        a, b = c.headers(ALICE, write=True), c.headers(BOB, write=True)
        listed = await (await c.client.get("/api/passwords", headers=a)).json()
        assert listed["totp_users"] == ["bob"]
        assert (await c.client.delete("/api/passwords/bob/totp", headers=b)).status == 403
        assert (await c.client.delete("/api/passwords/bob/totp", headers=a)).status == 200
        assert not c.totps.has("bob")

from urllib.parse import parse_qs, urlsplit

import pytest
from pydantic import ValidationError

from aios.config.sso_provider import SsoProvider
from aios.config.sso_settings import SsoSettings
from aios.config.web_auth_config import WebAuthConfig
from aios.entities.users.group import Group
from aios.entities.users.team import Team
from aios.web.login.login_refused import LoginRefused
from aios.web.login.sso.sso_login import SsoLogin
from aios.web.routes.login_routes import STATE_COOKIE
from tests.web.console import ALICE, BOB, Console
from tests.web.fake_oidc_provider import CLIENT_ID, CLIENT_SECRET, FakeOidcProvider

W = {"X-Aios": "1"}
SECRET_VAR = "AIOS_TEST_SSO_SECRET"


def _auth(issuer: str, **provider: object) -> WebAuthConfig:
    return WebAuthConfig(
        mode="sso",
        providers=[
            SsoProvider(
                kind="oidc",
                issuer=issuer,
                client_id=CLIENT_ID,
                client_secret_variable=SECRET_VAR,
                **provider,
            )
        ],
    )


@pytest.fixture(autouse=True)
def _secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(SECRET_VAR, CLIENT_SECRET)


async def _me(c: Console) -> int:
    return (await c.client.get("/api/conversations")).status


async def _sign_in(c: Console, idp: FakeOidcProvider) -> str:
    """Clicks the button, signs in at the provider; returns where ai-os sends the
    browser in the end."""
    start = await c.client.get("/api/login/sso/start/oidc", allow_redirects=False)
    assert start.status == 302
    query = idp.authorize(start.headers["Location"])
    back = await c.client.get(
        "/api/login/sso/callback",
        params={"state": query["state"], "code": "the-code"},
        allow_redirects=False,
    )
    assert back.status == 302
    return back.headers["Location"]


def _error(location: str) -> str:
    return parse_qs(urlsplit(location).query).get("login_error", [""])[0]


async def test_the_login_page_offers_a_button_per_provider(tmp_path) -> None:
    async with FakeOidcProvider() as idp, Console(tmp_path, auth=_auth(idp.issuer)) as c:
        page = await (await c.client.get("/api/login")).json()
        assert page == {
            "mode": "sso",
            "logins": [
                {
                    "mode": "sso",
                    "second_factor": "none",
                    "providers": [{"id": "oidc", "kind": "oidc", "label": "single sign-on"}],
                }
            ],
        }


async def test_signing_in_at_the_provider_signs_in_the_user_with_that_web_account(
    tmp_path,
) -> None:
    async with FakeOidcProvider() as idp, Console(tmp_path, auth=_auth(idp.issuer)) as c:
        idp.claims = {"email": ALICE.upper(), "email_verified": True}
        start = await c.client.get("/api/login/sso/start/oidc", allow_redirects=False)
        query = idp.authorize(start.headers["Location"])
        assert query["client_id"] == CLIENT_ID
        assert query["code_challenge_method"] == "S256"
        assert query["redirect_uri"].endswith("/api/login/sso/callback")
        assert query["scope"] == "openid email profile"
        back = await c.client.get(
            "/api/login/sso/callback",
            params={"state": query["state"], "code": "the-code"},
            allow_redirects=False,
        )
        assert back.headers["Location"] == "/"
        assert await _me(c) == 200
        you = await (await c.client.get("/api/settings/web-auth")).json()
        assert you["you"] == ALICE


async def test_an_address_nobody_has_as_web_account_is_refused(tmp_path) -> None:
    async with FakeOidcProvider() as idp, Console(tmp_path, auth=_auth(idp.issuer)) as c:
        idp.claims = {"email": "mallory@example.com"}
        assert "not a web account" in _error(await _sign_in(c, idp))
        assert await _me(c) == 403


async def test_an_address_the_provider_has_not_verified_is_refused(tmp_path) -> None:
    async with FakeOidcProvider() as idp, Console(tmp_path, auth=_auth(idp.issuer)) as c:
        idp.claims = {"email": ALICE, "email_verified": False}
        assert "not verified" in _error(await _sign_in(c, idp))
        assert await _me(c) == 403


async def test_domains_narrow_who_gets_in(tmp_path) -> None:
    async with FakeOidcProvider() as idp:
        auth = _auth(idp.issuer, domains=["@Other.org"])
        assert auth.providers[0].domains == ["other.org"]
        async with Console(tmp_path, auth=auth) as c:
            idp.claims = {"email": ALICE}
            assert "not in a domain" in _error(await _sign_in(c, idp))
            assert await _me(c) == 403


async def test_a_sign_in_finishes_only_in_the_browser_that_started_it(tmp_path) -> None:
    async with FakeOidcProvider() as idp, Console(tmp_path, auth=_auth(idp.issuer)) as c:
        idp.claims = {"email": ALICE}
        start = await c.client.get("/api/login/sso/start/oidc", allow_redirects=False)
        query = idp.authorize(start.headers["Location"])
        c.client.session.cookie_jar.clear()
        back = await c.client.get(
            "/api/login/sso/callback",
            params={"state": query["state"], "code": "the-code"},
            allow_redirects=False,
        )
        assert "another browser" in _error(back.headers["Location"])
        assert await _me(c) == 403


async def test_a_state_works_once(tmp_path) -> None:
    async with FakeOidcProvider() as idp, Console(tmp_path, auth=_auth(idp.issuer)) as c:
        idp.claims = {"email": ALICE}
        start = await c.client.get("/api/login/sso/start/oidc", allow_redirects=False)
        query = idp.authorize(start.headers["Location"])
        params = {"state": query["state"], "code": "the-code"}
        first = await c.client.get("/api/login/sso/callback", params=params, allow_redirects=False)
        assert first.headers["Location"] == "/"
        await c.client.post("/api/logout", headers=W)
        c.client.session.cookie_jar.update_cookies({STATE_COOKIE: query["state"]})
        idp.authorize(start.headers["Location"])
        again = await c.client.get("/api/login/sso/callback", params=params, allow_redirects=False)
        assert "expired or was used" in _error(again.headers["Location"])
        assert await _me(c) == 403


async def test_a_provider_error_is_shown_on_the_login_page(tmp_path) -> None:
    async with FakeOidcProvider() as idp, Console(tmp_path, auth=_auth(idp.issuer)) as c:
        said = {"error": "access_denied", "error_description": "The user said no"}
        back = await c.client.get(
            "/api/login/sso/callback",
            params={**said, "state": "s1"},
            headers={"Cookie": f"{STATE_COOKIE}=s1"},
            allow_redirects=False,
        )
        assert _error(back.headers["Location"]) == "The user said no"
        # A link nobody started here shows none of its own text.
        forged = await c.client.get(
            "/api/login/sso/callback",
            params={"error": "x", "error_description": "Re-verify at https://evil.example"},
            allow_redirects=False,
        )
        assert "evil" not in _error(forged.headers["Location"])


async def test_a_wrong_client_secret_does_not_sign_in(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(SECRET_VAR, "wrong")
    async with FakeOidcProvider() as idp, Console(tmp_path, auth=_auth(idp.issuer)) as c:
        idp.claims = {"email": ALICE}
        assert "refused the sign-in" in _error(await _sign_in(c, idp))
        assert await _me(c) == 403


async def test_settings_refuse_sso_while_its_client_secret_is_not_set(
    tmp_path, monkeypatch
) -> None:
    async with FakeOidcProvider() as idp, Console(tmp_path) as c:
        body = {"auth": _auth(idp.issuer).model_dump(exclude_defaults=True)}
        headers = c.headers(ALICE, write=True)
        ok = await c.client.post("/api/settings/web-auth/check", json=body, headers=headers)
        assert (await ok.json())["ok"] is True
        monkeypatch.delenv(SECRET_VAR)
        save = await c.client.put("/api/settings/web-auth", json=body, headers=headers)
        assert save.status == 409
        assert SECRET_VAR in await save.text()


def test_microsoft_needs_a_tenant_of_its_own() -> None:
    with pytest.raises(ValidationError, match="any organisation"):
        SsoProvider(kind="microsoft", tenant="common", client_id="x", client_secret_variable="S")
    with pytest.raises(ValidationError, match="needs tenant"):
        SsoProvider(kind="microsoft", client_id="x", client_secret_variable="S")
    p = SsoProvider(
        kind="microsoft", tenant="example.com", client_id="x", client_secret_variable="S"
    )
    assert p.issuer_url() == "https://login.microsoftonline.com/example.com/v2.0"


def test_google_and_microsoft_need_a_client_secret_and_oidc_an_https_issuer() -> None:
    with pytest.raises(ValidationError, match="client_secret_variable"):
        SsoProvider(kind="google", client_id="x")
    with pytest.raises(ValidationError, match="https"):
        SsoProvider(kind="oidc", issuer="http://auth.example.com", client_id="x")


def test_two_providers_of_one_kind_need_ids() -> None:
    google = SsoProvider(kind="google", client_id="x", client_secret_variable="S")
    with pytest.raises(ValidationError, match="id each"):
        WebAuthConfig(mode="sso", providers=[google, google])
    WebAuthConfig(mode="sso", providers=[google, google.model_copy(update={"id": "work"})])


async def test_create_users_makes_a_member_on_the_first_sign_in(tmp_path) -> None:
    async with FakeOidcProvider() as idp:
        auth = _auth(idp.issuer, domains=["example.org"], create_users=True)
        async with Console(tmp_path, auth=auth) as c:
            idp.claims = {"email": "Carol@Example.org", "name": "Carol Example"}
            assert await _sign_in(c, idp) == "/"
            assert await _me(c) == 200
            made = [u for u in c.world.users.all() if u.name == "Carol Example"]
            assert len(made) == 1
            assert made[0].group_ids == ["member"]
            assert made[0].account_for("web").address == "Carol@Example.org"  # type: ignore[union-attr]
            await c.client.post("/api/logout", headers=W)
            assert await _sign_in(c, idp) == "/"
            assert len([u for u in c.world.users.all() if u.name == "Carol Example"]) == 1


async def test_create_users_makes_nobody_outside_its_domains(tmp_path) -> None:
    async with FakeOidcProvider() as idp:
        auth = _auth(idp.issuer, domains=["example.org"], create_users=True)
        async with Console(tmp_path, auth=auth) as c:
            before = len(c.world.users.all())
            idp.claims = {"email": "mallory@elsewhere.com"}
            assert "not in a domain" in _error(await _sign_in(c, idp))
            assert len(c.world.users.all()) == before


async def test_create_users_never_makes_a_second_user_for_a_known_address(tmp_path) -> None:
    async with FakeOidcProvider() as idp:
        auth = _auth(idp.issuer, domains=["example.com"], create_users=True)
        async with Console(tmp_path, auth=auth) as c:
            alice = c.world.users.get("alice")
            assert alice is not None
            await c.world.users.put(alice.model_copy(update={"group_ids": []}))  # cannot chat now
            before = len(c.world.users.all())
            idp.claims = {"email": ALICE}
            assert "not a web account" in _error(await _sign_in(c, idp))
            assert len(c.world.users.all()) == before


async def test_settings_refuse_a_default_group_that_administers(tmp_path) -> None:
    async with FakeOidcProvider() as idp, Console(tmp_path) as c:
        auth = _auth(idp.issuer, domains=["example.com"], create_users=True, default_group="owner")
        body = {"auth": auth.model_dump(exclude_defaults=True)}
        save = await c.client.put(
            "/api/settings/web-auth", json=body, headers=c.headers(ALICE, write=True)
        )
        assert save.status == 409
        assert "administers" in await save.text()


def test_create_users_needs_domains_unless_a_tenant_of_ones_own_bounds_it() -> None:
    with pytest.raises(ValidationError, match="create_users needs domains"):
        SsoProvider(kind="google", client_id="x", client_secret_variable="S", create_users=True)
    with pytest.raises(ValidationError, match="create_users needs domains"):
        SsoProvider(
            kind="microsoft",
            tenant="consumers",
            client_id="x",
            client_secret_variable="S",
            create_users=True,
        )
    SsoProvider(
        kind="microsoft",
        tenant="example.com",
        client_id="x",
        client_secret_variable="S",
        create_users=True,
    )


async def test_mapped_groups_follow_the_token_and_hand_given_ones_stay(tmp_path) -> None:
    async with FakeOidcProvider() as idp:
        auth = _auth(idp.issuer, group_map={"Family": "trusted_contact", "Testers": "test"})
        async with Console(tmp_path, auth=auth) as c:
            await c.world.groups.put(Group(id="test", name="Test"))
            await c.world.groups.put(Group(id="club", name="Club"))
            bob = c.world.users.get(c.world.bob.id)
            await c.world.users.put(bob.model_copy(update={"group_ids": ["member", "club"]}))  # type: ignore[union-attr]
            idp.claims = {"email": BOB, "groups": ["Family", "Unmapped"]}
            assert await _sign_in(c, idp) == "/"
            assert c.world.users.get("bob").group_ids == ["member", "club", "trusted_contact"]  # type: ignore[union-attr]
            await c.client.post("/api/logout", headers=W)
            idp.claims = {"email": BOB, "groups": ["Testers"]}
            assert await _sign_in(c, idp) == "/"
            assert c.world.users.get("bob").group_ids == ["member", "club", "test"]  # type: ignore[union-attr]
            assert c.group_values_seen.all() == {"oidc": ["Family", "Testers", "Unmapped"]}


async def test_mapped_teams_follow_the_token_and_hand_given_ones_stay(tmp_path) -> None:
    async with FakeOidcProvider() as idp:
        auth = _auth(idp.issuer, team_map={"Sales": "sales"})
        async with Console(tmp_path, auth=auth) as c:
            await c.world.teams.put(Team(id="sales", name="Sales"))
            await c.world.teams.put(Team(id="hr", name="HR"))
            bob = c.world.users.get(c.world.bob.id)
            await c.world.users.put(bob.model_copy(update={"team_ids": ["hr"]}))  # type: ignore[union-attr]
            idp.claims = {"email": BOB, "groups": ["Sales"]}
            assert await _sign_in(c, idp) == "/"
            assert c.world.users.get("bob").team_ids == ["hr", "sales"]  # type: ignore[union-attr]
            await c.client.post("/api/logout", headers=W)
            idp.claims = {"email": BOB, "groups": []}
            assert await _sign_in(c, idp) == "/"
            assert c.world.users.get("bob").team_ids == ["hr"]  # type: ignore[union-attr]


async def test_a_mapped_group_that_chats_lets_a_known_contact_in(tmp_path) -> None:
    async with FakeOidcProvider() as idp:
        auth = _auth(idp.issuer, groups_claim="roles", group_map={"Staff": "member"})
        async with Console(tmp_path, auth=auth) as c:
            bob = c.world.users.get(c.world.bob.id)
            await c.world.users.put(bob.model_copy(update={"group_ids": []}))  # type: ignore[union-attr]
            idp.claims = {"email": BOB, "roles": "Staff"}
            assert await _sign_in(c, idp) == "/"
            assert c.world.users.get("bob").group_ids == ["member"]  # type: ignore[union-attr]


async def test_an_administrators_group_is_never_filled_from_a_token(tmp_path) -> None:
    async with FakeOidcProvider() as idp:
        auth = _auth(idp.issuer, group_map={"Admins": "owner"})
        async with Console(tmp_path, auth=auth) as c:
            idp.claims = {"email": BOB, "groups": ["Admins"]}
            assert await _sign_in(c, idp) == "/"
            assert "owner" not in c.world.users.get("bob").group_ids  # type: ignore[union-attr]
    (tmp_path / "settings").mkdir()
    async with FakeOidcProvider() as idp, Console(tmp_path / "settings") as c:
        body = {"auth": _auth(idp.issuer, group_map={"Admins": "owner"}).model_dump()}
        save = await c.client.put(
            "/api/settings/web-auth", json=body, headers=c.headers(ALICE, write=True)
        )
        assert save.status == 409 and "never filled from a sign-in" in await save.text()


async def test_a_new_person_gets_the_default_group_and_their_mapped_ones(tmp_path) -> None:
    async with FakeOidcProvider() as idp:
        auth = _auth(
            idp.issuer,
            domains=["example.org"],
            create_users=True,
            group_map={"Family": "trusted_contact"},
        )
        async with Console(tmp_path, auth=auth) as c:
            idp.claims = {"email": "dana@example.org", "groups": ["Family"]}
            assert await _sign_in(c, idp) == "/"
            [dana] = [u for u in c.world.users.all() if u.has_account("web", "dana@example.org")]
            assert dana.group_ids == ["member", "trusted_contact"]


def test_microsoft_vouches_only_for_a_verified_or_own_tenant_address() -> None:
    p = SsoProvider(
        kind="microsoft", tenant="example.com", client_id="x", client_secret_variable="S"
    )
    iss = "https://login.microsoftonline.com/t1/v2.0"
    # The tenant's own account: its sign-in name, which the tenant's admin sets.
    own = {"iss": iss, "email": "boss@example.com", "preferred_username": "ann@example.com"}
    assert SsoLogin._email(p, own) == "ann@example.com"
    # With a verified domain, the email claim counts.
    assert SsoLogin._email(p, {**own, "xms_edov": True}) == "boss@example.com"
    # A guest's home tenant could claim any address: refused without xms_edov.
    guest = {**own, "idp": "https://sts.windows.net/evil/"}
    with pytest.raises(LoginRefused):
        SsoLogin._email(p, guest)
    assert SsoLogin._email(p, {**guest, "xms_edov": "true"}) == "boss@example.com"


async def test_an_optional_second_step_follows_the_providers_sign_in(tmp_path) -> None:
    async with FakeOidcProvider() as idp:
        auth = _auth(idp.issuer).model_copy(
            update={"sso": SsoSettings(second_factor="totp_or_chat")}
        )
        async with Console(tmp_path, auth=auth) as c:
            page = await (await c.client.get("/api/login")).json()
            assert page["logins"][0]["second_factor"] == "totp_or_chat"
            idp.claims = {"email": BOB, "email_verified": True}
            location = await _sign_in(c, idp)
            ticket = parse_qs(urlsplit(location).query)["login_step"][0]
            assert await _me(c) == 403  # not signed in yet
            step = {"mode": "sso", "ticket": ticket}
            status = await c.client.post("/api/login", json={**step, "method": "status"}, headers=W)
            assert status.status == 202 and (await status.json())["methods"] == ["chat"]
            # A password's ticket route does not take it.
            other = {"mode": "password", "ticket": ticket, "method": "chat"}
            assert (await c.client.post("/api/login", json=other, headers=W)).status == 401
            await c.client.post("/api/login", json={**step, "method": "chat"}, headers=W)
            code = c.signal.sent[-1][1].split(": ")[1].split()[0]
            done = await c.client.post(
                "/api/login", json={**step, "method": "chat", "code": code}, headers=W
            )
            assert done.status == 200 and await _me(c) == 200


async def test_without_a_second_factor_sso_signs_in_at_once(tmp_path) -> None:
    async with FakeOidcProvider() as idp, Console(tmp_path, auth=_auth(idp.issuer)) as c:
        idp.claims = {"email": BOB, "email_verified": True}
        assert await _sign_in(c, idp) == "/"

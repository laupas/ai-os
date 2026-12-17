from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

import pytest

from aios.connectors.connector_authorizer import ConnectorAuthorizer
from aios.connectors.connector_tokens import ConnectorTokens
from aios.connectors.oauth_client import OAuthClient
from aios.connectors.oauth_error import OAuthError
from aios.entities.connectors.connector import Connector
from aios.entities.connectors.connector_token import ConnectorToken
from aios.entities.connectors.sign_in_mode import SignInMode
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.variables.secret_box import SecretBox
from tests.agents.agent_world import AgentWorld
from tests.connectors.fake_oauth_server import FakeOAuthServer
from tests.fakes.fake_clock import FakeClock

REDIRECT = "https://ai-os.example.com/api/oauth/callback"


class _HttpAllowed(ConnectorAuthorizer):
    """The fake server speaks plain http; production insists on https."""

    def url_of(self, name: str) -> str | None:
        connector = self._connectors.get(name)
        return connector.config.get("url") if connector else None


async def _world(tmp_path):  # type: ignore[no-untyped-def]
    oauth = FakeOAuthServer()
    await oauth.server.start_server()
    w = AgentWorld(tmp_path)
    clock = FakeClock()
    tokens = _tokens(tmp_path, clock=clock)
    w.connectors._tokens = tokens  # the catalog the agent world built, now with tokens
    await w.connector_store.put(Connector(id="homey", config={"type": "http", "url": oauth.url}))
    authorizer = _HttpAllowed(w.connectors, tokens, OAuthClient(), clock)
    return oauth, w, tokens, clock, authorizer


def _tokens(  # type: ignore[no-untyped-def]
    tmp_path, store: InMemoryDocumentStore | None = None, clock: FakeClock | None = None
) -> ConnectorTokens:
    collection: Collection[ConnectorToken] = Collection(
        CollectionDefinition(name="connector-tokens", entity=ConnectorToken),
        store or InMemoryDocumentStore(),
    )
    return ConnectorTokens(collection, SecretBox("a test key, long enough for one"), clock)


def _code_for(oauth: FakeOAuthServer, url: str) -> tuple[str, str]:
    query = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
    assert query["redirect_uri"] == REDIRECT and query["code_challenge_method"] == "S256"
    return query["state"], oauth.authorize(query["code_challenge"])


async def test_a_connector_is_signed_in_and_its_token_sent_and_renewed(tmp_path) -> None:
    oauth, w, tokens, clock, authorizer = await _world(tmp_path)
    try:
        url = await authorizer.start("homey", "alice", REDIRECT)
        assert url.startswith(f"{oauth.url}/oauth2/authorise?")
        state, code = _code_for(oauth, url)
        assert (await authorizer.finish(state, code, "alice", "Alice")).connector == "homey"
        token = tokens.shared("homey")
        assert token is not None and token.signed_in_by == "Alice"
        assert token.account is not None and token.account.name == "Alice A."
        assert token.account.details == {"Email": "alice@example.com"}
        assert w.connectors.servers()["homey"]["headers"]["Authorization"] == "Bearer access-1"
        with pytest.raises(OAuthError):  # the state is single-use
            await authorizer.finish(state, code, "alice", "Alice")
        await authorizer.renew_due()  # expires in 60 s, renewed 10 min ahead
        renewed = tokens.shared("homey")
        assert renewed is not None and renewed.access_token == "access-r1"
        assert renewed.refresh_token == "refresh-1"  # kept when the server does not rotate it
        assert renewed.account == token.account  # the renewal sent no id_token
        await authorizer.renew_due()  # now an hour left: nothing to do
        assert oauth.refreshes == 1
        await authorizer.sign_out("homey", None)
        assert "headers" not in w.connectors.servers()["homey"]
    finally:
        await oauth.server.close()


async def test_a_sign_in_cannot_be_finished_by_somebody_else(tmp_path) -> None:
    oauth, _, tokens, _, authorizer = await _world(tmp_path)
    try:
        state, code = _code_for(oauth, await authorizer.start("homey", "alice", REDIRECT))
        with pytest.raises(OAuthError):
            await authorizer.finish(state, code, "bob", "Bob")
        assert tokens.shared("homey") is None
    finally:
        await oauth.server.close()


async def test_only_an_https_connector_can_be_signed_in_to(tmp_path) -> None:
    w = AgentWorld(tmp_path)
    await w.connector_store.put(Connector(id="local", config={"command": "npx"}))
    await w.connector_store.put(Connector(id="plain", config={"url": "http://x.example"}))
    authorizer = ConnectorAuthorizer(w.connectors, _tokens(tmp_path), OAuthClient(), FakeClock())
    assert authorizer.url_of("local") is None and authorizer.url_of("plain") is None
    with pytest.raises(OAuthError):
        await authorizer.start("local", "alice", REDIRECT)


async def test_a_connector_with_its_own_client_skips_discovery_and_registration(
    tmp_path, monkeypatch
) -> None:
    oauth, w, tokens, _, authorizer = await _world(tmp_path)
    try:
        config = {
            "type": "http",
            "url": "https://mcp.example.com/mcp/v1",  # publishes no OAuth metadata
            "oauth": {
                "authorization_endpoint": "https://accounts.example.com/auth",
                "token_endpoint": f"{oauth.url}/oauth2/token",
                "client_id": "cid",
                "client_secret": "${CLIENT_SECRET}",
                "auth_method": "client_secret_basic",
                "scopes": ["mail.read", "mail.compose"],
                "params": {"access_type": "offline"},
            },
        }
        await w.connector_store.put(Connector(id="gmail", config=config))
        monkeypatch.setenv("CLIENT_SECRET", "secret")
        url = await authorizer.start("gmail", "alice", REDIRECT)
        assert url.startswith("https://accounts.example.com/auth?")
        query = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
        assert query["client_id"] == "cid" and query["access_type"] == "offline"
        assert query["scope"] == "mail.read mail.compose" and "resource" not in query
        state, code = _code_for(oauth, url)
        assert (await authorizer.finish(state, code, "alice", "Alice")).connector == "gmail"
        token = tokens.shared("gmail")
        assert token is not None and token.client_id == "cid" and token.resource is None
        server = w.connectors.servers()["gmail"]
        assert "oauth" not in server  # ai-os's key, never handed to Claude Code
        assert server["headers"]["Authorization"] == "Bearer access-1"
        assert "oauth" not in (w.connectors.server_config("gmail") or {})
    finally:
        await oauth.server.close()


async def test_an_own_client_signs_in_without_pkce_when_told(tmp_path, monkeypatch) -> None:
    oauth, w, tokens, _, authorizer = await _world(tmp_path)
    try:
        config = {
            "type": "http",
            "url": "https://mcp.example.com/mcp/v1",
            "oauth": {
                "authorization_endpoint": "https://www.linkedin.example/oauth/v2/authorization",
                "token_endpoint": f"{oauth.url}/oauth2/token",
                "client_id": "cid",
                "client_secret": "${CLIENT_SECRET}",
                "auth_method": "client_secret_basic",
                "pkce": False,
            },
        }
        await w.connector_store.put(Connector(id="linkedin", config=config))
        monkeypatch.setenv("CLIENT_SECRET", "secret")
        url = await authorizer.start("linkedin", "alice", REDIRECT)
        query = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
        assert "code_challenge" not in query and "code_challenge_method" not in query
        assert query["state"]
        code = oauth.authorize(None)  # the fake fails a verifier on such a code
        assert (await authorizer.finish(query["state"], code, "alice")).connector == "linkedin"
        token = tokens.shared("linkedin")
        assert token is not None and token.access_token == "access-1"
    finally:
        await oauth.server.close()


async def test_the_sign_in_of_a_disabled_connector_is_not_renewed(tmp_path) -> None:
    oauth, w, tokens, _, authorizer = await _world(tmp_path)
    try:
        state, code = _code_for(oauth, await authorizer.start("homey", "alice", REDIRECT))
        await authorizer.finish(state, code, "alice", "Alice")
        homey = w.connector_store.get("homey")
        assert homey is not None
        await w.connector_store.put(homey.model_copy(update={"enabled": False}))
        await authorizer.renew_due()  # due, but the connector is off
        assert oauth.requests == 1  # only the sign-in
        await w.connector_store.put(homey)
        await authorizer.renew_due()  # on again: renewed
        assert oauth.refreshes == 1
    finally:
        await oauth.server.close()


async def test_a_renewal_takes_the_current_client_secret_and_a_refused_one_waits(
    tmp_path, monkeypatch
) -> None:
    oauth, w, tokens, clock, authorizer = await _world(tmp_path)
    try:
        config = {
            "type": "http",
            "url": "https://mcp.example.com/mcp/v1",
            "oauth": {
                "authorization_endpoint": "https://accounts.example.com/auth",
                "token_endpoint": f"{oauth.url}/oauth2/token",
                "client_id": "cid",
                "client_secret": "${CLIENT_SECRET}",
                "auth_method": "client_secret_basic",
            },
        }
        await w.connector_store.put(Connector(id="outlook", config=config))
        monkeypatch.setenv("CLIENT_SECRET", "secret")
        state, code = _code_for(oauth, await authorizer.start("outlook", "alice", REDIRECT))
        await authorizer.finish(state, code, "alice", "Alice")
        monkeypatch.setenv("CLIENT_SECRET", "wrong")  # the stored "secret" is not used
        clock.advance(timedelta(minutes=5))  # the access token has run out
        await authorizer.renew_due()
        assert oauth.requests == 2 and oauth.refreshes == 0  # refused
        await authorizer.renew_due()
        assert oauth.requests == 2  # not asked again with the same secret
        monkeypatch.setenv("CLIENT_SECRET", "secret")  # a new secret in the console
        await authorizer.renew_due()
        renewed = tokens.shared("outlook")
        assert oauth.refreshes == 1 and renewed is not None
        assert renewed.access_token == "access-r1" and renewed.client_secret == "secret"
    finally:
        await oauth.server.close()


async def test_fresh_renews_a_users_sign_in_only_when_it_runs_out_soon(tmp_path) -> None:
    """A storage's sync reads with it outside a turn, also from a switched-off connector."""
    oauth, w, tokens, clock, authorizer = await _world(tmp_path)
    try:
        homey = w.connector_store.get("homey")
        assert homey is not None
        await w.connector_store.put(homey.model_copy(update={"sign_in": SignInMode.PER_USER}))
        url = await authorizer.start("homey", "alice", REDIRECT, own_account=True)
        state, code = _code_for(oauth, url)
        await authorizer.finish(state, code, "alice", "Alice")
        await w.connector_store.put(
            homey.model_copy(update={"sign_in": SignInMode.PER_USER, "enabled": False})
        )
        first = await authorizer.fresh("homey", "alice")  # a minute left: renewed
        assert first is not None and oauth.refreshes == 1
        assert (await authorizer.fresh("homey", "alice")) is not None
        assert oauth.refreshes == 1  # an hour left now: left alone
        assert (await authorizer.fresh("homey", "alice", force=True)) is not None
        assert oauth.refreshes == 2
        assert await authorizer.fresh("homey", "bob") is None
    finally:
        await oauth.server.close()

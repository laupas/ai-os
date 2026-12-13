from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from aios.connectors.code_connector_library import CodeConnectorLibrary
from aios.connectors.code_connectors import TOKEN_ENV, CodeConnectors
from aios.connectors.connector_authorizer import ConnectorAuthorizer
from aios.connectors.connector_catalog import ConnectorCatalog
from aios.connectors.connector_tokens import ConnectorTokens
from aios.connectors.oauth_client import OAuthClient
from aios.connectors.oauth_error import OAuthError
from aios.entities.connectors.connector import Connector
from aios.entities.connectors.connector_token import ConnectorToken
from aios.entities.connectors.sign_in_mode import SignInMode
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.variables.secret_box import SecretBox
from tests.fakes.fake_clock import FakeClock

FIXTURES = Path(__file__).parent / "fixtures"
REDIRECT = "https://ai-os.example/api/oauth/callback"
ALICE = User(id="alice", name="Alice")
NAME = "self-sign-in"


async def _world(tmp_path: Path, **settings: str):  # type: ignore[no-untyped-def]
    store: Collection[Connector] = Collection(
        CollectionDefinition(name="connectors", entity=Connector), InMemoryDocumentStore()
    )
    clock = FakeClock()
    tokens = ConnectorTokens(
        Collection(
            CollectionDefinition(name="connector-tokens", entity=ConnectorToken),
            InMemoryDocumentStore(),
        ),
        SecretBox("a test key, long enough for one"),
        clock,
    )
    code = CodeConnectors(CodeConnectorLibrary([FIXTURES]), tmp_path / "state", lambda: "UTC")
    config: dict = {"code": NAME, **({"settings": settings} if settings else {})}
    await store.put(Connector(id=NAME, config=config, sign_in=SignInMode.PER_USER))
    catalog = ConnectorCatalog(store, [], tokens=tokens, code=code)
    return catalog, tokens, clock, ConnectorAuthorizer(catalog, tokens, OAuthClient(), clock)


def _query(url: str) -> dict[str, str]:
    return {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}


async def test_the_connector_names_where_to_sign_in_from_its_settings(tmp_path) -> None:
    catalog, _, _, authorizer = await _world(tmp_path, login="https://idp.example/authorize")
    assert authorizer.can_sign_in(NAME)
    assert catalog.unavailable_for(ALICE) == [NAME]  # per user, not signed in yet
    url = await authorizer.start(NAME, "alice", REDIRECT, own_account=True)
    assert url.startswith("https://idp.example/authorize?")
    query = _query(url)
    assert query["client_id"] == "service-client" and query["redirect_uri"] == REDIRECT
    assert query["response_mode"] == "query" and query["seen"] == REDIRECT
    assert "code_challenge" not in query  # the service redeems the code without a verifier


async def test_the_connector_redeems_the_code_and_renews_the_session(tmp_path, caplog) -> None:
    caplog.set_level("INFO", logger="aios.connectors.connector_authorizer")
    catalog, tokens, clock, authorizer = await _world(tmp_path)
    state = _query(await authorizer.start(NAME, "alice", REDIRECT, own_account=True))["state"]
    assert (await authorizer.finish(state, "good-code", "alice", "Alice")).connector == NAME
    token = tokens.of_user(NAME, "alice")
    assert token is not None and token.by_connector and token.access_token == "session-1"
    assert token.account is not None and token.account.name == "Ada Lovelace"
    assert token.account.details == {"Employee": "1234"}
    assert catalog.servers(ALICE)[NAME]["env"][TOKEN_ENV] == "session-1"
    await authorizer.renew_due()  # expires in 60 s, renewed ahead, by the connector
    renewed = tokens.of_user(NAME, "alice")
    assert renewed is not None and renewed.access_token == "session-2"
    assert renewed.refresh_token == "session-2"
    assert renewed.account == token.account  # a renewal without one keeps it
    assert f"renewed the sign-in of connector {renewed.id}: opened a new session" in caplog.text


async def test_a_code_the_service_refuses_signs_nobody_in(tmp_path) -> None:
    _, tokens, _, authorizer = await _world(tmp_path)
    state = _query(await authorizer.start(NAME, "alice", REDIRECT, own_account=True))["state"]
    with pytest.raises(OAuthError, match="refused the code"):
        await authorizer.finish(state, "stolen-code", "alice", "Alice")
    assert tokens.of_user(NAME, "alice") is None

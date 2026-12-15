import stat
from datetime import timedelta

from aios.connectors.code_connectors import CodeConnectors
from aios.connectors.connector_token_files import ConnectorTokenFiles
from aios.connectors.connector_tokens import ConnectorTokens
from aios.entities.connectors.connector_token import ConnectorToken
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.variables.secret_box import SecretBox
from tests.connectors.test_connector_sign_in import REDIRECT, _code_for, _world
from tests.fakes.fake_clock import FakeClock


def _token(access: str = "access-1") -> ConnectorToken:
    return ConnectorToken(
        id="", connector="sharepoint", user_id="u1", access_token=access,
        token_endpoint="https://login.example/token", client_id="c",
    )  # fmt: skip


def _tokens(files: ConnectorTokenFiles) -> ConnectorTokens:
    collection: Collection[ConnectorToken] = Collection(
        CollectionDefinition(name="connector-tokens", entity=ConnectorToken),
        InMemoryDocumentStore(),
    )
    return ConnectorTokens(
        collection, SecretBox("a test key, long enough for one"), FakeClock(), files
    )


def test_a_file_holds_the_token_for_its_owner_alone(tmp_path) -> None:
    files = ConnectorTokenFiles(tmp_path / "tokens")
    path = files.write("sharepoint.user.u1", "access-1")
    assert path.read_text() == "access-1"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    assert [p.name for p in path.parent.iterdir()] == ["sharepoint.user.u1"]


def test_only_a_file_a_turn_asked_for_is_refreshed(tmp_path) -> None:
    files = ConnectorTokenFiles(tmp_path)
    files.refresh("entra.user.u1", "access-1")
    assert not files.path_of("entra.user.u1").exists()
    files.write("entra.user.u1", "access-1")
    files.refresh("entra.user.u1", "access-2")
    assert files.path_of("entra.user.u1").read_text() == "access-2"


async def test_a_renewal_reaches_the_file_and_a_sign_out_removes_it(tmp_path) -> None:
    tokens = _tokens(ConnectorTokenFiles(tmp_path))
    token = await tokens.put(_token("access-1"))
    path = tokens.file_of(token)
    assert path is not None and path.read_text() == "access-1"
    await tokens.put(token.model_copy(update={"access_token": "access-2"}))
    assert path.read_text() == "access-2"
    await tokens.delete("sharepoint", "u1")
    assert not path.exists()


async def test_a_code_connector_is_told_where_its_current_token_is(tmp_path) -> None:
    tokens = _tokens(ConnectorTokenFiles(tmp_path / "tokens"))
    token = await tokens.put(_token("access-1"))
    config = {"command": "python", "args": [], "env": {"AIOS_CONNECTOR_KEEP": "A", "A": "1"}}
    env = CodeConnectors.with_token(config, token.access_token, tokens.file_of(token))["env"]
    assert env["AIOS_ACCESS_TOKEN"] == "access-1"
    assert env["AIOS_ACCESS_TOKEN_FILE"] == str(tmp_path / "tokens" / "sharepoint.user.u1")
    assert set(env["AIOS_CONNECTOR_KEEP"].split(",")) == {
        "A", "AIOS_ACCESS_TOKEN", "AIOS_ACCESS_TOKEN_FILE",
    }  # fmt: skip


async def test_an_hour_long_token_is_renewed_halfway_not_ten_minutes_before(tmp_path) -> None:
    oauth, _, tokens, clock, authorizer = await _world(tmp_path)
    try:
        state, code = _code_for(oauth, await authorizer.start("homey", "alice", REDIRECT))
        await authorizer.finish(state, code, "alice", "Alice")
        await authorizer.renew_due()  # the first token lives 60 s: renewed at once
        assert oauth.refreshes == 1  # the new one lives an hour
        clock.advance(timedelta(minutes=29))
        await authorizer.renew_due()  # 31 minutes left: more than half
        assert oauth.refreshes == 1
        clock.advance(timedelta(minutes=2))
        await authorizer.renew_due()  # 29 minutes left: a turn would start short
        assert oauth.refreshes == 2
        renewed = tokens.shared("homey")
        assert renewed is not None and renewed.issued_at is not None
    finally:
        await oauth.server.close()


async def test_a_token_of_unknown_age_is_renewed_ten_minutes_ahead(tmp_path) -> None:
    oauth, _, tokens, clock, authorizer = await _world(tmp_path)
    try:
        state, code = _code_for(oauth, await authorizer.start("homey", "alice", REDIRECT))
        await authorizer.finish(state, code, "alice", "Alice")
        await authorizer.renew_due()
        stored = tokens.shared("homey")
        assert stored is not None
        await tokens.put(stored.model_copy(update={"issued_at": None}))  # stored before 2.35
        clock.advance(timedelta(minutes=45))
        await authorizer.renew_due()  # 15 minutes left
        assert oauth.refreshes == 1
        clock.advance(timedelta(minutes=6))
        await authorizer.renew_due()  # 9 minutes left
        assert oauth.refreshes == 2
    finally:
        await oauth.server.close()

import json
import os
from pathlib import Path

import pytest
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from aios.approvals.permission_settings import PermissionSettings
from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.config.app_config import AppConfig
from aios.connectors.code_connector_approval_rule import CodeConnectorApprovalRule
from aios.connectors.code_connector_launcher import CodeConnectorLauncher
from aios.connectors.code_connector_library import CodeConnectorLibrary
from aios.connectors.code_connector_manifest import CodeConnectorManifest
from aios.connectors.code_connectors import CodeConnectors
from aios.connectors.connector_catalog import ConnectorCatalog
from aios.entities.agents.agent import Agent
from aios.entities.agents.permission_values import PermissionValues
from aios.entities.connectors.connector import Connector
from aios.entities.users.user import User
from aios.entities.variables.variable import Variable
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.configurable_collections import ConfigurableCollections
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.variables.secret_box import SecretBox
from aios.variables.variable_resolver import VariableResolver

EXAMPLES = Path(__file__).parents[2] / "examples" / "code-connectors"


def _code(tmp_path: Path) -> CodeConnectors:
    return CodeConnectors(
        CodeConnectorLibrary([EXAMPLES, tmp_path / "code"]), tmp_path / "state", lambda: "UTC"
    )


async def _catalog(code: CodeConnectors, config: dict) -> ConnectorCatalog:
    store: Collection[Connector] = Collection(
        CollectionDefinition(name="connectors", entity=Connector), InMemoryDocumentStore()
    )
    await store.put(Connector(id="hello-world", config=config))
    return ConnectorCatalog(store, [], code=code)


def _call(tool: str, text: str) -> ToolCall:
    return ToolCall(
        tool_name=f"mcp__hello-world__{tool}",
        tool_input={"text": text},
        user=User(id="u", name="U"),
        conversation_id="c",
    )


def test_the_library_finds_connectors_and_skips_broken_ones(tmp_path) -> None:
    (tmp_path / "code" / "mine").mkdir(parents=True)
    (tmp_path / "code" / "mine" / "connector.yaml").write_text("description: Mine\n")
    (tmp_path / "code" / "broken").mkdir()
    (tmp_path / "code" / "broken" / "connector.yaml").write_text("unknown_key: 1\n")
    (tmp_path / "code" / "escape").mkdir()
    (tmp_path / "code" / "escape" / "connector.yaml").write_text("server: ../../x.py\n")
    names = [m.name for m in _code(tmp_path).library.all()]
    assert names == ["hello-world", "mine"]


def test_settings_are_defaults_then_the_connector_and_the_manifest_locks_some(
    tmp_path,
) -> None:
    code = _code(tmp_path)
    connector = Connector(
        id="hello-world", config={"code": "hello-world", "settings": {"greeting": "Hi"}}
    )
    assert code.settings(connector) == {"greeting": "Hi", "max_shout_length": 20}
    assert code.locked(connector) == {"max_shout_length"}


def test_a_declared_variable_reaches_the_server_with_its_default(tmp_path) -> None:
    folder = tmp_path / "code" / "mine"
    folder.mkdir(parents=True)
    (folder / "connector.yaml").write_text(
        "variables:\n"
        "  - {variable: MINE_KEY, label: Key}\n"
        "  - {variable: MINE_REGION, label: Region, secret: false, default: eu}\n"
    )
    resolver = VariableResolver(
        Collection(
            CollectionDefinition(name="variables", entity=Variable), InMemoryDocumentStore()
        ),
        SecretBox("a test key, long enough for one"),
        tmp_path / "files",
    )
    code = CodeConnectors(
        CodeConnectorLibrary([tmp_path / "code"]), tmp_path / "s", lambda: "UTC", resolver
    )
    env = code.launch_config(Connector(id="mine", config={"code": "mine"}))["env"]  # type: ignore[index]
    assert env["MINE_KEY"] == "${MINE_KEY}" and env["MINE_REGION"] == "eu"


async def test_a_code_connector_starts_with_only_what_it_declares(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("HELLO_TOKEN", "t")
    catalog = await _catalog(_code(tmp_path), {"code": "hello-world"})
    config = catalog.servers()["hello-world"]
    assert config["args"][:2] == ["-m", "aios.connectors.code_connector_launcher"]
    assert "t" not in config["args"]  # values travel in the environment only
    env = config["env"]
    assert env["HELLO_TOKEN"] == "t"
    assert json.loads(env["AIOS_CONNECTOR_SETTINGS"]) == {
        "greeting": "Hello",
        "max_shout_length": 20,
    }
    assert set(env["AIOS_CONNECTOR_KEEP"].split(",")) == set(env) - {"AIOS_CONNECTOR_KEEP"}
    assert (tmp_path / "state" / "hello-world").is_dir()


async def test_the_server_runs_and_sees_none_of_ai_os_s_secrets(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SLACK_BOT_TOKEN", "xoxb-secret")
    monkeypatch.setenv("HELLO_TOKEN", "t")
    config = (await _catalog(_code(tmp_path), {"code": "hello-world"})).servers()["hello-world"]
    # Claude Code starts a server with its own environment, which is ai-os's.
    params = StdioServerParameters(
        command=config["command"], args=config["args"], env={**os.environ, **config["env"]}
    )
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        assert {t.name for t in (await session.list_tools()).tools} == {"hello", "shout", "status"}
        greeting = (await session.call_tool("hello", {"name": "Ada"})).content[0].text
        status = json.loads((await session.call_tool("status", {})).content[0].text)
    assert greeting.startswith("Hello, Ada! (greeting number 1")
    assert status["token_set"] and status["greeted"] == 1
    assert "SLACK_BOT_TOKEN" not in status["environment"]
    assert not list((EXAMPLES / "hello-world").glob("__pycache__"))  # nothing written beside it


async def test_a_connector_naming_a_missing_code_connector_is_left_out(tmp_path) -> None:
    catalog = await _catalog(_code(tmp_path), {"code": "nowhere"})
    assert catalog.servers() == {} and catalog.server_config("hello-world") is None


def test_the_launcher_leaves_ai_os_secrets_behind() -> None:
    env = CodeConnectorLauncher.environment(
        {
            "PATH": "/bin",
            "AIOS_SECRETS_KEY": "secret",
            "SLACK_BOT_TOKEN": "xoxb",
            "HELLO_TOKEN": "t",
            "AIOS_CONNECTOR_KEEP": "HELLO_TOKEN",
        }
    )
    assert env == {"PATH": "/bin", "HELLO_TOKEN": "t", "PYTHONDONTWRITEBYTECODE": "1"}


def _approvals(tools: dict | None = None) -> PermissionSettings:
    agents: Collection[Agent] = Collection(
        CollectionDefinition(name="agents", entity=Agent), InMemoryDocumentStore()
    )
    settings = PermissionValues.parse(tools or {})
    return PermissionSettings(lambda: settings, agents, ConfigurableCollections())


async def test_a_call_is_asked_in_the_connectors_words_or_refused_by_it(tmp_path) -> None:
    code = _code(tmp_path)
    catalog = await _catalog(code, {"code": "hello-world"})
    rule = CodeConnectorApprovalRule(catalog, code, _approvals())
    asked = rule.evaluate(_call("shout", "hi"))
    assert asked.verdict is PolicyVerdict.ASK and asked.question == "Shout 'hi'?"  # type: ignore[union-attr]
    assert asked.preview.sections[0].body == "HI"  # type: ignore[union-attr]
    refused = rule.evaluate(_call("shout", "a text far too long to shout"))
    assert refused.verdict is PolicyVerdict.DENY and "too long" in refused.reason  # type: ignore[union-attr]
    assert rule.evaluate(_call("hello", "hi")) is None
    assert rule.evaluate(_call("hello", "hi").model_copy(update={"tool_name": "Read"})) is None


async def test_the_connector_s_settings_hold_in_the_preflight(tmp_path) -> None:
    code = _code(tmp_path)
    config = {"code": "hello-world", "settings": {"max_shout_length": 1}}
    rule = CodeConnectorApprovalRule(await _catalog(code, config), code, _approvals())
    assert rule.evaluate(_call("shout", "hi")).verdict is PolicyVerdict.DENY  # type: ignore[union-attr]


async def test_a_preflight_runs_without_any_sign_in(tmp_path, monkeypatch) -> None:
    code = _code(tmp_path)
    catalog = await _catalog(code, {"code": "hello-world"})
    seen: list[dict] = []
    preflight = code.preflight
    monkeypatch.setattr(
        code,
        "preflight",
        lambda config, tool, args: seen.append(config) or preflight(config, tool, args),
    )

    def signed_in(*_args, **_kwargs):  # type: ignore[no-untyped-def]
        raise AssertionError("a preflight must not get a turn's sign-in")

    monkeypatch.setattr(catalog, "server_config", signed_in)
    rule = CodeConnectorApprovalRule(catalog, code, _approvals())
    assert rule.evaluate(_call("shout", "hi")).verdict is PolicyVerdict.ASK  # type: ignore[union-attr]
    assert seen and "AIOS_ACCESS_TOKEN" not in seen[0]["env"]


async def test_settings_override_the_manifest_but_not_its_refusal(tmp_path) -> None:
    code = _code(tmp_path)
    catalog = await _catalog(code, {"code": "hello-world"})
    allowed = CodeConnectorApprovalRule(
        catalog, code, _approvals({"mcp__hello-world__shout": "allow"})
    )
    assert allowed.evaluate(_call("shout", "hi")) is None
    refused = allowed.evaluate(_call("shout", "a text far too long to shout"))
    assert refused.verdict is PolicyVerdict.DENY  # type: ignore[union-attr]
    asked = CodeConnectorApprovalRule(catalog, code, _approvals({"mcp__hello-world__*": "ask"}))
    assert asked.evaluate(_call("hello", "hi")).verdict is PolicyVerdict.ASK  # type: ignore[union-attr]


def test_the_old_trading_section_is_refused_rather_than_dropped() -> None:
    with pytest.raises(ValueError, match="code connector"):
        AppConfig.model_validate({"trading": {"max_chf_per_day": 100}})


def test_a_check_that_breaks_does_not_pass(tmp_path) -> None:
    script = tmp_path / "s.py"
    script.write_text("import sys; print('not json'); sys.exit(0)\n")
    config = {"command": "python3", "args": [str(script)], "env": {}}
    result = _code(tmp_path).check(config)
    assert not result.ok and result.detail


def test_options_that_break_are_an_error_not_a_crash(tmp_path) -> None:
    script = tmp_path / "s.py"
    script.write_text("import sys; sys.exit('no list ' + sys.argv[2])\n")
    config = {"command": "python3", "args": [str(script)], "env": {}}
    result = _code(tmp_path).options(config, "pairs")
    assert result.options == [] and "no list pairs" in result.error

    script.write_text('print(\'{"options": "BTC"}\')\n')
    assert "no options" in _code(tmp_path).options(config, "pairs").error


def test_the_lists_a_schema_offers() -> None:
    manifest = CodeConnectorManifest(
        name="x",
        settings={
            "type": "object",
            "properties": {
                "pair": {"type": "string", "x-options": "pairs"},
                "map": {"type": "object", "additionalProperties": {"x-options": "coins"}},
            },
        },
    )
    assert manifest.option_lists() == {"pairs", "coins"}


def test_a_second_connector_of_the_same_code_reads_its_own_variables(tmp_path) -> None:
    code = _code(tmp_path)
    names = {"variables": {"HELLO_TOKEN": "WORK_HELLO_TOKEN"}}
    connector = Connector(id="work", config={"code": "hello-world", **names})
    env = code.launch_config(connector)["env"]  # type: ignore[index]
    assert env["HELLO_TOKEN"] == "${WORK_HELLO_TOKEN}"
    manifest = code.manifest_of(connector)
    assert manifest is not None
    assert [f.variable for f in CodeConnectors.fields(connector, manifest)] == ["WORK_HELLO_TOKEN"]

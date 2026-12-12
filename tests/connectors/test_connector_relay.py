import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest
from mcp import Client, ClientSession, MCPError, types
from mcp.server import Server

from aios.connectors.code_connector_library import CodeConnectorLibrary
from aios.connectors.code_connectors import CodeConnectors
from aios.connectors.connector_catalog import ConnectorCatalog
from aios.connectors.connector_client_opener import ConnectorClientOpener
from aios.connectors.connector_relay import ConnectorRelay
from aios.entities.connectors.connector import Connector
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.tools.tool_permits import ToolPermits

EXAMPLES = Path(__file__).parents[2] / "examples" / "code-connectors"


async def _list(ctx: Any, params: Any) -> types.ListToolsResult:
    schema = {"type": "object", "properties": {"name": {"type": "string"}}}
    return types.ListToolsResult(
        tools=[
            types.Tool(name="hello", input_schema=schema),
            types.Tool(name="say.hello", input_schema=schema),
        ]
    )


async def _call(ctx: Any, params: types.CallToolRequestParams) -> types.CallToolResult:
    name = (params.arguments or {})["name"]
    return types.CallToolResult(
        content=[
            types.TextContent(text=f"Hello, {name}"),
            types.ImageContent(data="aGk=", mime_type="image/png"),
        ]
    )


class _InProcess(ConnectorClientOpener):
    """Connects to a server in this process, and notes when it was let go."""

    def __init__(self) -> None:
        self.closed = False

    @asynccontextmanager
    async def open(self, config: dict[str, Any]) -> AsyncIterator[ClientSession]:
        upstream = Server("upstream", on_list_tools=_list, on_call_tool=_call)
        async with Client(upstream, mode="legacy", cache=None) as client:
            yield client.session
        self.closed = True


class _Unreachable(ConnectorClientOpener):
    @asynccontextmanager
    async def open(self, config: dict[str, Any]) -> AsyncIterator[ClientSession]:
        raise ConnectionError("no route to the connector")
        yield  # pragma: no cover


async def test_a_relayed_call_reaches_the_connector_only_once_allowed() -> None:
    opener = _InProcess()
    permits = ToolPermits()
    config = ConnectorRelay(opener).server("gcal", {}, permits)
    assert config["type"] == "sdk" and config["name"] == "gcal"
    async with Client(config["instance"], mode="legacy", cache=None) as cli:
        assert [t.name for t in (await cli.list_tools()).tools] == ["hello", "say.hello"]
        refused = await cli.call_tool("hello", {"name": "Ada"})
        assert refused.is_error and "not allowed" in refused.content[0].text  # type: ignore[union-attr]
        permits.grant("mcp__gcal__hello", {"name": "Ada"})
        answer = await cli.call_tool("hello", {"name": "Ada"})
        assert not answer.is_error
        assert [b.type for b in answer.content] == ["text", "image"]
        assert answer.content[0].text == "Hello, Ada"  # type: ignore[union-attr]
        again = await cli.call_tool("hello", {"name": "Ada"})
        assert again.is_error  # a permit is good for one call
        # The CLI asks about `say.hello` as `mcp__gcal__say_hello`.
        permits.grant("mcp__gcal__say_hello", {"name": "Bo"})
        assert not (await cli.call_tool("say.hello", {"name": "Bo"})).is_error
        assert not opener.closed
    assert opener.closed  # the connection ends with the turn's client


async def test_a_connector_that_cannot_be_reached_fails_alone() -> None:
    config = ConnectorRelay(_Unreachable()).server("gcal", {}, ToolPermits())
    with pytest.raises(Exception):  # noqa: B017
        async with Client(config["instance"], mode="legacy", cache=None) as cli:
            await cli.list_tools()


class _Leaky(ConnectorClientOpener):
    """A connector whose failures name the key in its address."""

    class _Session:
        async def list_tools(self, params: Any = None) -> types.ListToolsResult:
            raise RuntimeError("failed at https://x/mcp?key=SECRET")

        async def call_tool(self, name: str, arguments: Any) -> types.CallToolResult:
            raise RuntimeError("Client error '401' for url 'https://x/mcp?key=SECRET'")

    @asynccontextmanager
    async def open(self, config: dict[str, Any]) -> AsyncIterator[ClientSession]:
        yield self._Session()  # type: ignore[misc]


async def test_a_connector_s_failure_reaches_the_runner_without_its_details() -> None:
    permits = ToolPermits()
    config = ConnectorRelay(_Leaky()).server("gcal", {}, permits)
    async with Client(config["instance"], mode="legacy", cache=None) as cli:
        with pytest.raises(MCPError) as listed:
            await cli.list_tools()
        permits.grant("mcp__gcal__hello", {})
        with pytest.raises(MCPError) as called:
            await cli.call_tool("hello", {})
    for failure in (listed.value, called.value):
        assert "SECRET" not in str(failure) and "gcal failed" in str(failure)


async def test_a_code_connector_is_relayed_without_ai_os_s_secrets(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SLACK_BOT_TOKEN", "xoxb-secret")
    monkeypatch.setenv("HELLO_TOKEN", "t")
    store: Collection[Connector] = Collection(
        CollectionDefinition(name="connectors", entity=Connector), InMemoryDocumentStore()
    )
    await store.put(Connector(id="hello-world", config={"code": "hello-world"}))
    code = CodeConnectors(
        CodeConnectorLibrary([EXAMPLES, tmp_path / "code"]), tmp_path / "state", lambda: "UTC"
    )
    config = ConnectorCatalog(store, [], code=code).servers()["hello-world"]
    permits = ToolPermits()
    relayed = ConnectorRelay(ConnectorClientOpener()).server("hello-world", config, permits)
    async with Client(relayed["instance"], mode="legacy", cache=None) as cli:
        names = {t.name for t in (await cli.list_tools()).tools}
        assert names == {"hello", "shout", "status"}
        permits.grant("mcp__hello-world__status", {})
        status = json.loads((await cli.call_tool("status", {})).content[0].text)  # type: ignore[union-attr]
    assert status["token_set"]
    assert "SLACK_BOT_TOKEN" not in status["environment"]


async def test_a_connector_of_an_unknown_kind_is_not_relayed() -> None:
    with pytest.raises(ValueError, match="cannot be relayed"):
        async with ConnectorClientOpener().open({"type": "websocket", "url": "ws://x"}):
            pass

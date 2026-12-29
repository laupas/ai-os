import logging
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from claude_agent_sdk import McpSdkServerConfig
from mcp import ClientSession, MCPError, types
from mcp.server import Server

from aios.connectors.connector_client_opener import ConnectorClientOpener
from aios.tools.tool_permits import ToolPermits

log = logging.getLogger(__name__)

REFUSED = "Refused: this call was not allowed."
FAILED = "The connector {name} failed; the details are in ai-os's log."
UNSAFE = re.compile(r"[^A-Za-z0-9_-]")
"""What the CLI replaces with `_` in the names of servers and tools."""


class ConnectorRelay:
    """Offers a connector to a CLI on a runner as an in-process server of ai-os,
    so the connector itself, with its secrets and sign-ins, stays here.

    The server keeps the connector's name, so its tools keep theirs
    (`mcp__<connector>__<tool>`) and every rule about them still applies. Its
    lifespan holds the connection: the SDK starts the server with the CLI's first
    message to it and stops it when the turn's client closes, and a connector that
    cannot be reached fails that server alone, as a broken one would in ai-os.

    Like ai-os's own tools, a call runs only with the permit `can_use_tool` granted
    for that tool and input (`ToolPermits`): the CLI on a runner is not trusted to
    ask first. The permit is under the name the CLI asked about, which it builds
    from the connector's and the tool's names with `UNSAFE` characters replaced.

    A failure reaches the runner only as an error the connector sent itself
    (`MCPError`); any other is passed on as one that says just that the connector
    failed (mcp would otherwise send only "Internal server error"). Its own message
    can hold what must stay here, such as an address with a key in it.

    What the connector says beyond its tools (its instructions, notifications)
    does not pass; the connectors in use have none that matter."""

    def __init__(self, opener: ConnectorClientOpener) -> None:
        self._opener = opener

    def server(self, name: str, config: dict[str, Any], permits: ToolPermits) -> McpSdkServerConfig:
        opener = self._opener
        prefix = f"mcp__{UNSAFE.sub('_', name)}__"
        permits.expect(prefix)

        @asynccontextmanager
        async def connected(_: Server[ClientSession]) -> AsyncIterator[ClientSession]:
            try:
                async with opener.open(config) as session:
                    yield session
            except Exception as exc:
                log.warning("could not relay the connector %s: %s", name, exc)
                raise

        @asynccontextmanager
        async def failing_quietly(doing: str) -> AsyncIterator[None]:
            try:
                yield
            except MCPError:
                raise
            except Exception as exc:
                log.warning("the relayed connector %s could not %s: %s", name, doing, exc)
                raise MCPError(types.INTERNAL_ERROR, FAILED.format(name=name)) from None

        async def list_tools(
            ctx: Any, params: types.PaginatedRequestParams | None
        ) -> types.ListToolsResult:
            session: ClientSession = ctx.lifespan_context
            async with failing_quietly("list its tools"):
                return await session.list_tools(params=params)

        async def call_tool(ctx: Any, params: types.CallToolRequestParams) -> types.CallToolResult:
            arguments = dict(params.arguments or {})
            if not permits.take(prefix + UNSAFE.sub("_", params.name), arguments):
                log.warning("refused %s%s from a runner: not allowed first", prefix, params.name)
                return types.CallToolResult(
                    content=[types.TextContent(text=REFUSED)], is_error=True
                )
            session: ClientSession = ctx.lifespan_context
            async with failing_quietly(f"run {params.name}"):
                result = await session.call_tool(params.name, arguments)
            if not isinstance(result, types.CallToolResult):
                raise RuntimeError(f"{name} answered {params.name} with an unexpected result")
            return result

        server: Server[ClientSession] = Server(
            name, lifespan=connected, on_list_tools=list_tools, on_call_tool=call_tool
        )
        return McpSdkServerConfig(type="sdk", name=name, instance=server)

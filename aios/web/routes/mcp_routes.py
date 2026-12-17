import warnings
from collections.abc import AsyncIterator
from typing import Any

from aiohttp import web
from mcp import types
from mcp.server import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.shared.exceptions import MCPDeprecationWarning

from aios.web.mcp.asgi_bridge import AsgiBridge
from aios.web.mcp.mcp_tools import McpTools
from aios.web.web_auth import MCP_PATH, WebAuth
from aios.web.web_caller import WebCaller
from aios.web.web_routes import WebRoutes

SINGLE_EXCHANGE = "2026-07-28"
"""The first protocol version without a handshake (and without logging)."""
CALLER_KEY = "aios.caller"
"""Where the bridge puts the caller `WebAuth` decided on, for the tool handlers."""


class McpRoutes(WebRoutes):
    """`/mcp`: ai-os as an MCP server, for a user's MCP client (Claude Code, Claude
    Desktop, another agent) with an MCP token (`TokenKind.MCP`, decided in
    `WebAuth`). The tools are `McpTools`.

    The MCP SDK's Streamable HTTP transport serves it, stateless: every request
    stands alone, so nothing about a client is kept between requests, and both the
    handshake protocol and the single-exchange one of 2026-07-28 are spoken. It runs
    inside this server through `AsgiBridge`, behind the same sign-in, rate limits
    and audit as everything else."""

    def __init__(self, tools: McpTools, version: str = "") -> None:
        self._tools = tools
        self._bridge = AsgiBridge()
        self._manager = StreamableHTTPSessionManager(app=self._server(version), stateless=True)

    def register(self, app: web.Application) -> None:
        app.router.add_route("POST", MCP_PATH, self._serve)
        app.router.add_route("GET", MCP_PATH, self._serve)
        app.router.add_route("DELETE", MCP_PATH, self._serve)
        app.cleanup_ctx.append(self._running)

    async def _running(self, app: web.Application) -> AsyncIterator[None]:
        async with self._manager.run():
            yield

    async def _serve(self, request: web.Request) -> web.StreamResponse:
        caller = WebAuth.caller(request)
        return await self._bridge.serve(request, self._manager.handle_request, {CALLER_KEY: caller})

    def _server(self, version: str) -> Server[Any]:
        tools = self._tools

        async def list_tools(
            ctx: Any, params: types.PaginatedRequestParams | None
        ) -> types.ListToolsResult:
            caller: WebCaller = ctx.request.scope[CALLER_KEY]
            return types.ListToolsResult(tools=await tools.tools(caller))

        async def call_tool(ctx: Any, params: types.CallToolRequestParams) -> types.CallToolResult:
            caller: WebCaller = ctx.request.scope[CALLER_KEY]
            beats = 0

            async def keepalive() -> None:
                # Progress, where the client asked for it. A client on the handshake
                # protocol also gets a log line: on its stream that is the only
                # notification sure to be sent. From 2026-07-28 on the transport
                # pings by itself while a call runs.
                nonlocal beats
                beats += 1
                await ctx.session.report_progress(beats, message="still working")
                if ctx.protocol_version < SINGLE_EXCHANGE:
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore", MCPDeprecationWarning)
                        await ctx.session.send_log_message(
                            "info", "ai-os is still working", related_request_id=ctx.request_id
                        )

            return await tools.call(caller, params.name, dict(params.arguments or {}), keepalive)

        return Server(
            "ai-os",
            version=version,
            instructions=(
                "ai-os is the user's own assistant with their agents, tools and memories. "
                "Use `ask` to hand it a question or a task; continue with the same "
                "conversation_id to follow up."
            ),
            on_list_tools=list_tools,
            on_call_tool=call_tool,
        )

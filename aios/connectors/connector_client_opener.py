import os
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Any

import httpx2
from mcp import Client, ClientSession, StdioServerParameters
from mcp.client.sse import sse_client
from mcp.client.streamable_http import streamable_http_client

from aios.connectors.code_connector_launcher import BASE

PASSED_ON = (
    *BASE,
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "NO_PROXY",
    "http_proxy",
    "https_proxy",
    "no_proxy",
    "NODE_EXTRA_CA_CERTS",
    "REQUESTS_CA_BUNDLE",
)
"""What a program gets from ai-os's environment: locale, time zone, certificates
and proxies, never a secret. The rest it gets from its config."""


class ConnectorClientOpener:
    """Connects to a connector from the config a turn would hand the CLI
    (`ConnectorCatalog.servers`): a program over stdio (`command`), or a server at
    an address (`type: http` or `sse`, with its `headers`).

    A program gets the minimal environment MCP gives every server, the harmless
    parts of ai-os's own (`PASSED_ON`) and what its config names, never the rest:
    that environment holds secrets. A code connector's launcher narrows it
    further, to what its manifest declares.

    It speaks the initialize handshake, as the CLI does, so every server that
    works in a turn works here."""

    @asynccontextmanager
    async def open(self, config: dict[str, Any]) -> AsyncIterator[ClientSession]:
        async with AsyncExitStack() as stack:
            server = await self._server(config, stack)
            client = await stack.enter_async_context(Client(server, mode="legacy", cache=None))
            yield client.session

    @staticmethod
    async def _server(config: dict[str, Any], stack: AsyncExitStack) -> Any:
        kind = config.get("type") or ("stdio" if "command" in config else None)
        headers = {str(k): str(v) for k, v in (config.get("headers") or {}).items()}
        if kind == "stdio":
            return StdioServerParameters(
                command=str(config["command"]),
                args=[str(a) for a in config.get("args") or []],
                env={
                    **{k: v for k, v in os.environ.items() if k in PASSED_ON},
                    **{str(k): str(v) for k, v in (config.get("env") or {}).items()},
                },
            )
        if kind == "http":
            http = await stack.enter_async_context(
                httpx2.AsyncClient(headers=headers, timeout=httpx2.Timeout(30, read=300))
            )
            return streamable_http_client(str(config["url"]), http_client=http)
        if kind == "sse":
            return sse_client(str(config["url"]), headers=headers)
        raise ValueError(f"a connector of type {kind!r} cannot be relayed")

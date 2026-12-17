import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

log = logging.getLogger(__name__)

KEEPALIVE_SECONDS = 20.0
"""How often a waiting call says it is still there: a proxy in front (Cloudflare
gives up after 100 seconds of silence) must never see a quiet connection."""

Keepalive = Callable[[], Awaitable[None]]


class McpWait:
    """Waits for something an MCP call answers with (a turn, an approval, a
    connector's tool), telling the client every `KEEPALIVE_SECONDS` that it is
    still there. What is waited for is never cancelled here: past the limit the
    caller decides what to say, and the work goes on."""

    @staticmethod
    async def until(task: asyncio.Future[Any], keepalive: Keepalive, limit: float) -> bool:
        """True once `task` is done; False when `limit` seconds passed first."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + limit
        while True:
            left = deadline - loop.time()
            if left <= 0:
                return False
            done, _ = await asyncio.wait({task}, timeout=min(KEEPALIVE_SECONDS, left))
            if done:
                return True
            try:
                await keepalive()
            except Exception as exc:  # a client that went away: the work goes on anyway
                log.info("mcp: could not tell the client it still runs: %s", exc)

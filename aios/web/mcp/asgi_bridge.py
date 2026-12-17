import asyncio
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

from aiohttp import web

Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
AsgiApp = Callable[
    [Scope, Callable[[], Awaitable[Message]], Callable[[Message], Awaitable[None]]],
    Awaitable[None],
]


class AsgiBridge:
    """Serves one aiohttp request with an ASGI app, so a library that only speaks
    ASGI (the MCP SDK's HTTP transport) runs inside ai-os's own server, behind its
    sign-in, rate limits and audit, rather than on a port of its own.

    The body is read first, under aiohttp's size limit, and handed over in one
    piece. The answer is streamed as the app sends it, which is what lets a
    server-sent event stream stay open. `extra` goes into the scope, for the app's
    handlers to read (the caller the middleware already decided on)."""

    async def serve(
        self, request: web.Request, app: AsgiApp, extra: dict[str, Any] | None = None
    ) -> web.StreamResponse:
        body = await request.read()
        handed = False
        gone = asyncio.Event()
        response: web.StreamResponse | None = None

        async def receive() -> Message:
            nonlocal handed
            if not handed:
                handed = True
                return {"type": "http.request", "body": body, "more_body": False}
            await gone.wait()  # until aiohttp cancels the handler
            return {"type": "http.disconnect"}

        async def send(message: Message) -> None:
            nonlocal response
            if message["type"] == "http.response.start":
                response = web.StreamResponse(status=message["status"])
                for name, value in message.get("headers", []):
                    response.headers.add(name.decode("latin-1"), value.decode("latin-1"))
                await response.prepare(request)
            elif message["type"] == "http.response.body" and response is not None:
                chunk = message.get("body", b"")
                if chunk:
                    await response.write(chunk)
                if not message.get("more_body", False):
                    await response.write_eof()

        await app(self._scope(request, extra or {}), receive, send)
        if response is None:
            raise web.HTTPInternalServerError(text="the handler sent no answer")
        return response

    @staticmethod
    def _scope(request: web.Request, extra: dict[str, Any]) -> Scope:
        host, _, port = request.host.partition(":")
        return {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": request.method,
            "scheme": request.scheme,
            "path": request.path,
            "raw_path": request.raw_path.split("?", 1)[0].encode(),
            "query_string": request.query_string.encode(),
            "root_path": "",
            "headers": [
                (name.lower().encode("latin-1"), value.encode("latin-1"))
                for name, value in request.headers.items()
            ],
            "client": (request.remote or "", 0),
            "server": (host, int(port) if port.isdigit() else 80),
            **extra,
        }

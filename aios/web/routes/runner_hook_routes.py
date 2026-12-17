import asyncio
import json
import logging
from importlib.metadata import version
from pathlib import Path

from aiohttp import WSMsgType, web

from aios.runners.install_script import InstallScript
from aios.runners.runner_join import RunnerJoin
from aios.runners.runner_link import RunnerLink
from aios.runners.runner_registry import RunnerRegistry
from aios.web.public_address import PublicAddress
from aios.web.request_body import RequestBody
from aios.web.runner_join_request import RunnerJoinRequest
from aios.web.web_routes import WebRoutes

log = logging.getLogger(__name__)


class RunnerHookRoutes(WebRoutes):
    """What a runner computer calls, outside the console's sign-in (`/hooks/`):

    - `GET /hooks/runner/install.sh` and the client wheel: public, they hold nothing
      secret, and a join token is needed to do anything with them.
    - `POST /hooks/runner/join`: trades a join token and a public key for the
      runner's secret. A wrong token answers 404.
    - `GET /hooks/runner/connect`: the runner's WebSocket, with
      `Authorization: Bearer <secret>`. Its first message says what it is (hello);
      then runs are started over it (`RunnerLink`).
    """

    MAX_MESSAGE = 64 * 1024 * 1024
    HELLO_TIMEOUT = 15.0

    def __init__(
        self,
        join: RunnerJoin,
        registry: RunnerRegistry,
        dist_dir: Path,
        public_url: str | None,
    ) -> None:
        self._join = join
        self._registry = registry
        self._dist = Path(dist_dir)
        self._address = PublicAddress(public_url)

    def register(self, app: web.Application) -> None:
        app.router.add_get("/hooks/runner/install.sh", self._install)
        app.router.add_get("/hooks/runner/{wheel:aios_runner-[A-Za-z0-9_.+-]+\\.whl}", self._wheel)
        app.router.add_post("/hooks/runner/join", self._redeem)
        app.router.add_get("/hooks/runner/connect", self._connect)

    def wheel(self) -> Path | None:
        wheels = sorted(self._dist.glob("aios_runner-*.whl")) if self._dist.is_dir() else []
        return wheels[-1] if wheels else None

    async def _install(self, request: web.Request) -> web.Response:
        wheel = self.wheel()
        if wheel is None:
            raise web.HTTPNotFound(text="this ai-os has no runner client; build the image")
        text = InstallScript.render(
            self._address.of(request, ""), wheel.name, version("claude-agent-sdk")
        )
        return web.Response(text=text, content_type="text/x-shellscript")

    async def _wheel(self, request: web.Request) -> web.StreamResponse:
        wheel = self.wheel()
        if wheel is None or wheel.name != request.match_info["wheel"]:
            raise web.HTTPNotFound(text="no such file")
        return web.FileResponse(wheel)

    async def _redeem(self, request: web.Request) -> web.Response:
        body = await RequestBody.parse(request, RunnerJoinRequest)
        joined = await self._join.redeem(body.token, body.public_key)
        if joined is None:
            raise web.HTTPNotFound(text="no such join token, or it was used or expired")
        runner, secret = joined
        log.info("runner %s joined", runner.id)
        return web.json_response({"runner": runner.id, "secret": secret})

    async def _connect(self, request: web.Request) -> web.StreamResponse:
        scheme, _, secret = request.headers.get("Authorization", "").partition(" ")
        runner = (
            await self._join.authenticate(secret.strip())
            if scheme.casefold() == "bearer" and secret.strip()
            else None
        )
        if runner is None:
            raise web.HTTPNotFound(text="no such runner")
        ws = web.WebSocketResponse(heartbeat=30, max_msg_size=self.MAX_MESSAGE)
        await ws.prepare(request)
        try:
            hello = await ws.receive_json(timeout=self.HELLO_TIMEOUT)
        except (TimeoutError, ValueError, TypeError):
            await ws.close(message=b"expected hello")
            return ws
        lock = asyncio.Lock()

        async def send(message: dict) -> None:
            async with lock:
                await ws.send_json(message)

        link = RunnerLink(runner.id, send, hello if isinstance(hello, dict) else {}, ws.close)
        self._registry.connect(link)
        try:
            async for message in ws:
                if message.type == WSMsgType.TEXT:
                    try:
                        data = json.loads(message.data)
                    except ValueError:
                        continue
                    if isinstance(data, dict):
                        link.receive(data)
                elif message.type in {WSMsgType.ERROR, WSMsgType.CLOSE}:
                    break
        finally:
            self._registry.disconnect(link)
        return ws

import asyncio
import contextlib
import logging
import time
from collections.abc import Callable
from urllib.parse import urlparse

from aiohttp import WSMsgType, web
from pydantic import ValidationError

from aios.audit.audit_trail import AuditTrail
from aios.config.app_config import AppConfig
from aios.entities.audit.audit_action import AuditAction
from aios.entities.users.permission import Permission
from aios.shell.pty_shell import PtyShell
from aios.shell.shell_launcher import ShellLauncher
from aios.shell.shell_resize import ShellResize
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes

log = logging.getLogger(__name__)

AREA = "shell"


class ShellRoutes(WebRoutes):
    """A terminal into ai-os's container, for administrators while `shell.enabled`
    is on (checked when a session starts, so the switch applies at once): otherwise
    404.

    `GET /api/shell?cols=&rows=` is a WebSocket. Binary messages from the browser are
    keys, text messages a `ShellResize`; what the shell prints comes back binary.
    A browser sends the session cookie with a WebSocket from any site and the
    `X-Aios` header cannot be added to one, so the `Origin` must be this console's
    own. Each session's start and end are in the audit trail.
    """

    MAX_SESSIONS = 4
    MAX_MESSAGE = 1024 * 1024

    def __init__(
        self,
        live: Callable[[], AppConfig],
        launcher: ShellLauncher,
        trail: AuditTrail,
        public_url: str | None = None,
    ) -> None:
        self._live = live
        self._launcher = launcher
        self._trail = trail
        self._public_url = public_url
        self._open = 0

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/shell", self._connect)

    async def _connect(self, request: web.Request) -> web.StreamResponse:
        """A shell session, over a WebSocket."""
        config = self._live().shell
        if not config.enabled:
            raise web.HTTPNotFound(text="the shell is off: Settings → Shell")
        caller = WebAuth.caller(request, Permission.ADMINISTER)
        if not self._same_origin(request):
            raise web.HTTPForbidden(text="the shell opens only from the console itself")
        if self._open >= self.MAX_SESSIONS:
            raise web.HTTPTooManyRequests(text="too many shell sessions are open")
        cols = self._number(request, "cols", 80, 2, 1000)
        rows = self._number(request, "rows", 24, 1, 500)
        ws = web.WebSocketResponse(heartbeat=30, max_msg_size=self.MAX_MESSAGE)
        await ws.prepare(request)
        self._open += 1
        started = time.monotonic()
        shell: PtyShell | None = None
        pump: asyncio.Task[None] | None = None
        try:
            shell = await self._launcher.start(cols, rows)
            log.warning("shell: %s opened a session (pid %s)", caller.user.name, shell.pid)
            await self._trail.record(AREA, "session opened", AuditAction.PERFORMED)
            pump = asyncio.create_task(self._pump(shell, ws))
            await self._feed(shell, ws, config.idle_minutes * 60)
        finally:
            self._open -= 1
            if pump is not None:
                pump.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await pump
            if shell is not None:
                await shell.close()
                minutes = max(1, round((time.monotonic() - started) / 60))
                log.warning("shell: %s's session ended", caller.user.name)
                await self._trail.record(
                    AREA, "session closed", AuditAction.PERFORMED, detail=f"{minutes} min"
                )
            if not ws.closed:
                await ws.close()
        return ws

    @staticmethod
    async def _pump(shell: PtyShell, ws: web.WebSocketResponse) -> None:
        """What the shell prints, to the browser; the socket closes when it ends."""
        while (chunk := await shell.read()) is not None:
            if ws.closed:
                return
            try:
                await ws.send_bytes(chunk)
            except ConnectionError:
                return
        await ws.close(message=b"the shell ended")

    @staticmethod
    async def _feed(shell: PtyShell, ws: web.WebSocketResponse, idle: float) -> None:
        """Keys and sizes from the browser, until it goes or stays idle too long."""
        while not ws.closed:
            try:
                message = await ws.receive(timeout=idle)
            except TimeoutError:
                await ws.close(message=b"closed after being idle")
                return
            if message.type == WSMsgType.BINARY:
                shell.write(message.data)
            elif message.type == WSMsgType.TEXT:
                try:
                    size = ShellResize.model_validate_json(message.data)
                except ValidationError:
                    continue
                shell.resize(size.cols, size.rows)
            elif message.type in {WSMsgType.CLOSE, WSMsgType.CLOSING, WSMsgType.CLOSED}:
                return
            elif message.type == WSMsgType.ERROR:
                return

    def _same_origin(self, request: web.Request) -> bool:
        origin = request.headers.get("Origin")
        if not origin:
            return False
        host = urlparse(origin).netloc.casefold()
        allowed = {request.host.casefold()}
        if self._public_url:
            allowed.add(urlparse(self._public_url).netloc.casefold())
        return bool(host) and host in allowed

    @staticmethod
    def _number(request: web.Request, name: str, default: int, low: int, high: int) -> int:
        try:
            return max(low, min(int(request.query.get(name, default)), high))
        except ValueError:
            return default

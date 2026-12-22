from aiohttp import web

from aios.web.login.console_users import ConsoleUsers
from aios.web.login.login_throttle import LoginThrottle
from aios.web.login.qr_code import QrCode
from aios.web.login.totp import Totp
from aios.web.login.web_totps import WebTotps
from aios.web.request_body import RequestBody
from aios.web.totp_request import TotpRequest
from aios.web.web_auth import WebAuth
from aios.web.web_caller import WebCaller
from aios.web.web_routes import WebRoutes


class TotpRoutes(WebRoutes):
    """One's own authenticator app, for the password login's second step: set it up,
    get new recovery codes, remove it. Whoever has an app proves it (a code from it
    or a recovery code) before replacing or removing it or getting new codes, so a
    browser left signed in is not enough. Wrong codes count like wrong sign-ins.
    Resetting someone else's app is `PasswordRoutes`'."""

    def __init__(self, totps: WebTotps, throttle: LoginThrottle) -> None:
        self._totps = totps
        self._throttle = throttle

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/me/totp", self._read)
        app.router.add_post("/api/me/totp/start", self._start)
        app.router.add_post("/api/me/totp/confirm", self._confirm)
        app.router.add_post("/api/me/totp/recovery", self._recovery)
        app.router.add_delete("/api/me/totp", self._remove)

    async def _read(self, request: web.Request) -> web.Response:
        user_id = WebAuth.caller(request).user.id
        return web.json_response(
            {
                "enabled": self._totps.has(user_id),
                "recovery_left": self._totps.recovery_left(user_id),
            }
        )

    async def _start(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        if self._totps.has(caller.user.id):
            await self._prove(request, caller)
        secret = self._totps.begin(caller.user.id)
        uri = Totp.uri(secret, ConsoleUsers.address_of(caller.user) or caller.user.name)
        return web.json_response({"secret": secret, "uri": uri, "qr": QrCode.data_uri(uri)})

    async def _confirm(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        body = await RequestBody.parse(request, TotpRequest)
        self._check_throttle(caller)
        codes = await self._totps.finish(caller.user.id, body.code)
        if codes is None:
            self._throttle.failed(self._key(caller))
            raise web.HTTPForbidden(text="wrong or expired code; start the setup again if needed")
        self._throttle.succeeded(self._key(caller))
        return web.json_response({"recovery_codes": codes})

    async def _recovery(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        await self._prove(request, caller)
        return web.json_response({"recovery_codes": await self._totps.new_recovery(caller.user.id)})

    async def _remove(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        await self._prove(request, caller)
        await self._totps.clear(caller.user.id)
        return web.json_response({"ok": True})

    async def _prove(self, request: web.Request, caller: WebCaller) -> None:
        """A code from the app, or a recovery code."""
        user_id = caller.user.id
        if not self._totps.has(user_id):
            raise web.HTTPNotFound(text="no authenticator app is set up")
        body = await RequestBody.parse(request, TotpRequest)
        self._check_throttle(caller)
        if await self._totps.verify(user_id, body.code) or await self._totps.use_recovery(
            user_id, body.code
        ):
            self._throttle.succeeded(self._key(caller))
            return
        self._throttle.failed(self._key(caller))
        raise web.HTTPForbidden(text="give a code from your authenticator app, or a recovery code")

    def _check_throttle(self, caller: WebCaller) -> None:
        if self._throttle.blocked(self._key(caller)):
            raise web.HTTPTooManyRequests(text="too many wrong codes; try again in a few minutes")

    @staticmethod
    def _key(caller: WebCaller) -> str:
        return f"user:{caller.user.id}"

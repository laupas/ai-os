from aiohttp import web

from aios.entities.users.permission import Permission
from aios.updates.aios_update_watch import AiosUpdateWatch
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes


class AiosUpdateRoutes(WebRoutes):
    """The check for a newer ai-os: what it last found, and Check now. Administrators only."""

    def __init__(self, watch: AiosUpdateWatch) -> None:
        self._watch = watch

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/aios/updates", self._status)
        app.router.add_post("/api/aios/updates/check", self._check)

    async def _status(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        return web.json_response(self._watch.status())

    async def _check(self, request: web.Request) -> web.Response:
        """Runs the check at once, whether or not it is on."""
        WebAuth.caller(request, Permission.ADMINISTER)
        await self._watch.check_now()
        return web.json_response(self._watch.status())

from aiohttp import web

from aios.cleanup.cleanup_job import CleanupJob
from aios.entities.users.permission import Permission
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes


class CleanupRoutes(WebRoutes):
    """The data cleanup: what it last did, and Run now. Administrators only."""

    def __init__(self, job: CleanupJob) -> None:
        self._job = job

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/cleanup", self._status)
        app.router.add_post("/api/cleanup/run", self._run)

    async def _status(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        return web.json_response(self._job.status())

    async def _run(self, request: web.Request) -> web.Response:
        """Cleans at once with the saved settings, whether or not the schedule is on."""
        WebAuth.caller(request, Permission.ADMINISTER)
        await self._job.run_now()
        return web.json_response(self._job.status())

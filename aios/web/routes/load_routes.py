from aiohttp import web

from aios.admission.load_board import LoadBoard
from aios.entities.users.permission import Permission
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes


class LoadRoutes(WebRoutes):
    """`/api/load`: turns running and waiting, runners and memory, for those who
    view logs (the Health page shows it)."""

    def __init__(self, board: LoadBoard) -> None:
        self._board = board

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/load", self._load)

    async def _load(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.VIEW_LOGS)
        report = await self._board.report()
        return web.json_response(report.model_dump(mode="json"))

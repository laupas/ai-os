from aiohttp import web

from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.web.memory_auto_apply_request import MemoryAutoApplyRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes


class MemoryAutoApplyRoutes(WebRoutes):
    """Each user's own choice under Your settings whether memory consolidation may
    change their own memories without asking first. Always the caller's own, kept on
    the user (so it is in the audit trail); shared memories are asked either way."""

    def __init__(self, users: Collection[User]) -> None:
        self._users = users

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/me/memory-consolidation", self._get)
        app.router.add_put("/api/me/memory-consolidation", self._set)

    async def _get(self, request: web.Request) -> web.Response:
        return web.json_response({"auto_apply": self._own(request).memory_auto_apply})

    async def _set(self, request: web.Request) -> web.Response:
        user = self._own(request)
        body = await RequestBody.parse(request, MemoryAutoApplyRequest)
        saved = await self._users.put(
            user.model_copy(update={"memory_auto_apply": body.auto_apply})
        )
        return web.json_response({"auto_apply": saved.memory_auto_apply})

    def _own(self, request: web.Request) -> User:
        caller = WebAuth.caller(request)
        user = self._users.get(caller.user.id)
        if user is None:
            raise web.HTTPNotFound(text="no such user")
        return user

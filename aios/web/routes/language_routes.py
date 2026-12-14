from aiohttp import web

from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.web.language_request import LanguageRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes


class LanguageRoutes(WebRoutes):
    """Each user's own language: the console's, and the one ai-os writes to them in on
    every channel. Always the caller's own; an administrator sets someone else's under
    People. Kept on the user, so agents and channels read it from there."""

    def __init__(self, users: Collection[User]) -> None:
        self._users = users

    def register(self, app: web.Application) -> None:
        app.router.add_put("/api/me/language", self._set)

    async def _set(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        body = await RequestBody.parse(request, LanguageRequest)
        user = self._users.get(caller.user.id)
        if user is None:
            raise web.HTTPNotFound(text="no such user")
        saved = await self._users.put(user.model_copy(update={"language": body.language}))
        return web.json_response({"language": saved.language})

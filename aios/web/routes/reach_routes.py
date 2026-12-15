from aiohttp import web

from aios.conversations.thread_opener import ThreadOpener
from aios.entities.users.reach import WEB, Reach
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.web.reach_request import ReachRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes


class ReachRoutes(WebRoutes):
    """Each user's own choice of where ai-os opens conversations they did not start
    (`Reach`): a trigger's run, a workflow's question. Always the caller's own. Kept
    on the user, where `ThreadOpener` reads it.

    The answer lists the chat channels the caller can be reached on now (on, able
    to start a conversation, and with an account of theirs), the ones to choose from."""

    def __init__(self, users: Collection[User], threads: ThreadOpener) -> None:
        self._users = users
        self._threads = threads

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/me/reach", self._get)
        app.router.add_put("/api/me/reach", self._set)

    async def _get(self, request: web.Request) -> web.Response:
        user = self._own(request)
        return web.json_response(self._shown(user))

    async def _set(self, request: web.Request) -> web.Response:
        user = self._own(request)
        body = await RequestBody.parse(request, ReachRequest)
        known = self._threads.starting()
        unknown = sorted(name for name in body.names() if name not in known or name == WEB)
        if unknown:
            raise web.HTTPBadRequest(
                text=f"not a chat channel that is on and can start a conversation: "
                f"{', '.join(unknown)}"
            )
        reach = Reach(runs=body.runs, questions=body.questions)
        saved = await self._users.put(user.model_copy(update={"reach": reach}))
        return web.json_response(self._shown(saved))

    def _own(self, request: web.Request) -> User:
        caller = WebAuth.caller(request)
        user = self._users.get(caller.user.id)
        if user is None:
            raise web.HTTPNotFound(text="no such user")
        return user

    def _shown(self, user: User) -> dict[str, object]:
        return {
            **user.reach.model_dump(mode="json"),
            "channels": [name for name in self._threads.reachable(user) if name != WEB],
            "console": WEB in self._threads.reachable(user),
        }

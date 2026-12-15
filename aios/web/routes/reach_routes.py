from aiohttp import web

from aios.conversations.thread_opener import ThreadOpener
from aios.entities.users.reach import WEB, Reach
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.tools.message_routes import MessageRoutes
from aios.users.default_groups import DefaultGroups
from aios.web.reach_request import ReachRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes


class ReachRoutes(WebRoutes):
    """Each user's own choice of where ai-os reaches them with what they did not
    start (`Reach`): a trigger's run, a workflow's question, ai-os's own notices
    (owners only get those), a message. Always the caller's own. Kept on the user,
    where `ThreadOpener` and `MessageRoutes` read it.

    The answer lists what the caller can choose from now: the chat channels a
    conversation can be started with them on, and the ways a message reaches them."""

    def __init__(
        self, users: Collection[User], threads: ThreadOpener, routes: MessageRoutes
    ) -> None:
        self._users = users
        self._threads = threads
        self._routes = routes

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/me/reach", self._get)
        app.router.add_put("/api/me/reach", self._set)

    async def _get(self, request: web.Request) -> web.Response:
        return web.json_response(self._shown(self._own(request)))

    async def _set(self, request: web.Request) -> web.Response:
        user = self._own(request)
        body = await RequestBody.parse(request, ReachRequest)
        known = self._threads.starting()
        unknown = sorted(n for n in body.chat_names() if n not in known or n == WEB)
        if unknown:
            raise web.HTTPBadRequest(
                text=f"not a chat channel that is on and can start a conversation: "
                f"{', '.join(unknown)}"
            )
        ways = self._routes.ways(user)
        wrong = [n for n in body.messages or [] if n not in ways]
        if wrong:
            raise web.HTTPBadRequest(text=f"a message cannot reach you via {', '.join(wrong)}")
        reach = Reach(**body.model_dump())
        saved = await self._users.put(user.model_copy(update={"reach": reach}))
        return web.json_response(self._shown(saved))

    def _own(self, request: web.Request) -> User:
        caller = WebAuth.caller(request)
        user = self._users.get(caller.user.id)
        if user is None:
            raise web.HTTPNotFound(text="no such user")
        return user

    def _shown(self, user: User) -> dict[str, object]:
        reachable = self._threads.reachable(user)
        return {
            **user.reach.model_dump(mode="json"),
            "channels": [name for name in reachable if name != WEB],
            "console": WEB in reachable,
            "ways": self._routes.ways(user),
            "owner": DefaultGroups.OWNER in user.group_ids,
        }

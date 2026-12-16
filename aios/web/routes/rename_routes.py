from aiohttp import web

from aios.entities.triggers.trigger import Trigger
from aios.entities.users.permission import Permission
from aios.renames.rename_error import RenameError
from aios.renames.rename_kind import RenameKind
from aios.renames.rename_service import RenameService
from aios.storage.collection import Collection
from aios.web.rename_request import RenameRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_caller import WebCaller
from aios.web.web_routes import WebRoutes


class RenameRoutes(WebRoutes):
    """Renames an agent, skill, connector, webhook destination, workflow or trigger
    with everything that refers to it, in one commit. Each kind needs the right that
    edits it; GET says what a rename would change first. A trigger is renamed, like
    it is edited, only by its own user or an administrator (a run acts with that
    user's rights)."""

    def __init__(self, service: RenameService, triggers: Collection[Trigger] | None = None) -> None:
        self._service = service
        self._triggers = triggers

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/rename/{kind}/{id}", self._preview)
        app.router.add_post("/api/rename/{kind}/{id}", self._rename)

    async def _preview(self, request: web.Request) -> web.Response:
        """What renaming it would change, and the text that only mentions it."""
        kind = self._kind(request)
        self._check_scope(WebAuth.caller(request, kind.permission), kind, request)
        try:
            report = self._service.preview(kind, request.match_info["id"])
        except RenameError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc
        return web.json_response(report.model_dump())

    async def _rename(self, request: web.Request) -> web.Response:
        kind = self._kind(request)
        self._check_scope(WebAuth.caller(request, kind.permission), kind, request)
        body = await RequestBody.parse(request, RenameRequest)
        try:
            report = await self._service.rename(kind, request.match_info["id"], body.name.strip())
        except RenameError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc
        return web.json_response({"name": body.name.strip(), **report.model_dump()})

    def _check_scope(self, caller: WebCaller, kind: RenameKind, request: web.Request) -> None:
        if kind is not RenameKind.TRIGGER or caller.can(Permission.ADMINISTER):
            return
        trigger = self._triggers.get(request.match_info["id"]) if self._triggers else None
        if trigger is None or trigger.user_id != caller.user.id:
            raise web.HTTPNotFound(text="no such trigger")

    @staticmethod
    def _kind(request: web.Request) -> RenameKind:
        try:
            return RenameKind(request.match_info["kind"])
        except ValueError as exc:
            raise web.HTTPNotFound(text="nothing of that kind is renamed") from exc

import asyncio
from typing import Any

from aiohttp import web
from pydantic import ValidationError

from aios.config_repo.git_document_store import GitDocumentStore
from aios.entities.users.permission import Permission
from aios.storage.collection import Collection
from aios.variables.secret_extractor import SecretExtractor
from aios.web.request_body import RequestBody
from aios.web.restore_request import RestoreRequest
from aios.web.web_auth import WebAuth
from aios.web.web_caller import WebCaller
from aios.web.web_routes import WebRoutes

READ = {
    "agents": Permission.MANAGE_AGENTS,
    "skills": Permission.MANAGE_SKILLS,
    "connectors": Permission.MANAGE_CONNECTORS,
}
RESTORE = {
    "skills": Permission.MANAGE_SKILLS,
    "connectors": Permission.MANAGE_CONNECTORS,
}


class HistoryRoutes(WebRoutes):
    """The git history of one agent, skill, connector or trigger: its commits, what
    each changed, and bringing an earlier version back. Reading it takes the right
    that manages the collection (`READ`); everything else, and bringing back an
    earlier agent, which would skip `AgentEditScope`, takes `administer`.

    A restore is a new commit with the old content, never a rewrite of history, and
    goes through the entity model like any save, so a version that no longer
    validates is refused rather than written.
    """

    def __init__(
        self,
        store: GitDocumentStore,
        collections: list[Collection[Any]],
        secrets: SecretExtractor | None = None,
    ) -> None:
        self._store = store
        self._collections = {c.name: c for c in collections}
        self._secrets = secrets

    def register(self, app: web.Application) -> None:
        base = "/api/history/{collection}/{id}"
        app.router.add_get(base, self._log)
        app.router.add_get(base + "/{commit}", self._diff)
        app.router.add_post(base + "/restore", self._restore)

    async def _log(self, request: web.Request) -> web.Response:
        self._allow(request, READ)
        path = self._path(request)
        entries = await asyncio.to_thread(self._store.repo.log, path)
        return web.json_response({"path": path, "commits": entries})

    async def _diff(self, request: web.Request) -> web.Response:
        self._allow(request, READ)
        commit = self._commit(request.match_info["commit"])
        diff = await asyncio.to_thread(self._store.repo.diff, commit, self._path(request))
        return web.json_response({"diff": diff})

    async def _restore(self, request: web.Request) -> web.Response:
        self._allow(request, RESTORE)
        collection, doc_id = self._collection(request), request.match_info["id"]
        body = await RequestBody.parse(request, RestoreRequest)
        path = self._path(request)
        text = await asyncio.to_thread(self._store.repo.show, body.commit, path)
        if text is None:
            raise web.HTTPNotFound(text="it did not exist in that commit")
        layout = self._store.layout(collection.name)
        try:
            item = collection.parse(layout.parse(text, doc_id))
        except (ValueError, ValidationError) as exc:
            raise web.HTTPBadRequest(text=f"that version no longer loads: {exc}") from exc
        item = await self._without_secrets(collection.name, item, WebAuth.caller(request))
        await collection.put(item)
        return web.json_response({"ok": True})

    async def _without_secrets(self, collection: str, item: Any, caller: WebCaller) -> Any:
        """An older version may hold a secret written before saves moved them out:
        restored, it goes through `SecretExtractor` like any save."""
        if self._secrets is None:
            return item
        if collection == "connectors":
            config, _ = await self._secrets.extract(item.id, item.config, caller.user.name)
            return item.model_copy(update={"config": config})
        if collection == "webhooks":
            extracted, _ = await self._secrets.extract(
                item.id, {"headers": item.headers}, caller.user.name, kind="webhook"
            )
            return item.model_copy(update={"headers": extracted["headers"]})
        return item

    @staticmethod
    def _allow(request: web.Request, rights: dict[str, Permission]) -> None:
        name = request.match_info["collection"]
        WebAuth.caller(request, rights.get(name, Permission.ADMINISTER))

    def _collection(self, request: web.Request) -> Collection[Any]:
        collection = self._collections.get(request.match_info["collection"])
        if collection is None:
            raise web.HTTPNotFound(text="no history for that")
        return collection

    def _path(self, request: web.Request) -> str:
        collection = self._collection(request)
        try:
            return self._store.path_of(collection.name, request.match_info["id"])
        except ValueError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc

    @staticmethod
    def _commit(value: str) -> str:
        try:
            return RestoreRequest(commit=value).commit
        except ValidationError as exc:
            raise web.HTTPBadRequest(text="not a commit id") from exc

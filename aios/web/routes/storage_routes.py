import asyncio
import mimetypes
from pathlib import PurePosixPath
from urllib.parse import quote

from aiohttp import web

from aios.agents.agent_catalog import AgentCatalog
from aios.connectors.connector_tokens import ConnectorTokens
from aios.entities.knowledge.knowledge_collection import KnowledgeCollection
from aios.entities.storages.storage import Storage
from aios.entities.triggers.trigger import Trigger
from aios.entities.triggers.trigger_run_start import TriggerRunStart
from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.storages.readable_artifacts import ReadableArtifacts
from aios.storages.storage_access import StorageAccess
from aios.storages.storage_author import StorageAuthor
from aios.storages.storage_data_remover import StorageDataRemover
from aios.storages.storage_file_error import StorageFileError
from aios.storages.storage_files import StorageFiles
from aios.storages.storage_path import StoragePath
from aios.storages.sync.connector_token_source import ConnectorTokenSource
from aios.storages.sync.storage_sync import StorageSync
from aios.storages.sync.sync_providers import SyncProviders
from aios.storages.sync.sync_state_file import SyncStateFile
from aios.tools.storage_write_content import StorageWriteContent
from aios.triggers.trigger_runner import TriggerRunner
from aios.web.request_body import RequestBody
from aios.web.routes.artifact_routes import HTML_CSP, TEXT_CSP
from aios.web.storage_file_request import StorageFileRequest
from aios.web.storage_request import StorageRequest
from aios.web.web_auth import WebAuth
from aios.web.web_caller import WebCaller
from aios.web.web_routes import WebRoutes

CHUNK = 256 * 1024
INLINE = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".txt", ".md", ".markdown", ".csv", ".json"}
HTML = {".html", ".htm"}


class StorageRoutes(WebRoutes):
    """Storages and their files. Administrators make and change storages; anyone with
    the chat permission sees the storages available to them, and changes the files of
    those they are a writer of (`StorageAccess`). A storage someone may not read answers
    as if it did not exist.

    A file is served as an attachment unless it is a picture, text or Markdown
    (shown as text) or HTML, which runs sandboxed like an artifact (`HTML_CSP`).
    A storage a knowledge collection reads, or a trigger syncs, is not deleted.

    A storage that mirrors a folder (`sync`) is read-only here; its row says how its
    last sync went, and an administrator may start one now, through the trigger
    that syncs it (so it runs as that trigger's user, with their sign-in)."""

    def __init__(
        self,
        storages: Collection[Storage],
        access: StorageAccess,
        files: StorageFiles,
        agents: AgentCatalog,
        groups: Collection[Group],
        knowledge: Collection[KnowledgeCollection],
        artifacts: ReadableArtifacts,
        content: StorageWriteContent,
        remover: StorageDataRemover,
        triggers: Collection[Trigger] | None = None,
        runner: TriggerRunner | None = None,
        sync_state: SyncStateFile | None = None,
        sync_providers: SyncProviders | None = None,
        sync_tokens: ConnectorTokenSource | None = None,
        running: StorageSync | None = None,
        sign_ins: ConnectorTokens | None = None,
        users: Collection[User] | None = None,
    ) -> None:
        self._sign_ins = sign_ins
        self._users = users
        self._triggers = triggers
        self._runner = runner
        self._sync_state = sync_state
        self._sync_providers = sync_providers
        self._sync_tokens = sync_tokens
        self._running = running
        self._tasks: set[asyncio.Task[None]] = set()
        self._remover = remover
        self._storages = storages
        self._access = access
        self._files = files
        self._agents = agents
        self._groups = groups
        self._knowledge = knowledge
        self._artifacts = artifacts
        self._content = content

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/storages", self._list)
        app.router.add_post("/api/storages", self._create)
        app.router.add_put("/api/storages/{name}", self._save)
        app.router.add_delete("/api/storages/{name}", self._delete)
        app.router.add_get("/api/storages/{name}/files", self._files_of)
        app.router.add_get("/api/storages/{name}/file", self._download)
        app.router.add_put("/api/storages/{name}/file", self._upload)
        app.router.add_delete("/api/storages/{name}/file", self._delete_file)
        app.router.add_post("/api/storages/{name}/folders", self._make_folder)
        app.router.add_post("/api/storages/{name}/move", self._move)
        app.router.add_get("/api/storages/{name}/versions", self._versions)
        app.router.add_post("/api/storages/{name}/restore", self._restore)
        app.router.add_post("/api/storages/{name}/from-artifact", self._from_artifact)
        app.router.add_post("/api/storages/{name}/sync", self._sync_now)
        app.router.add_get("/api/storages/sync-check", self._sync_check)

    async def _list(self, request: web.Request) -> web.Response:
        """The storages available to the caller, with whether they may change each;
        administrators also get each storage's settings and what the editor offers."""
        caller = WebAuth.caller(request, Permission.CHAT)
        admin = caller.can(Permission.ADMINISTER)
        body: dict = {
            "storages": [
                self._row(s, caller, admin) for s in self._access.readable_by(caller.user)
            ],
            "max_file_mb": self._files.max_bytes() // 1024**2,
            "administrator": admin,
        }
        if admin:
            body["agents"] = [a.id for a in self._agents.all() if a.id != AgentCatalog.CONFIGURATOR]
            body["sync_connectors"] = (
                self._sync_tokens.usable(self._sync_providers.all())
                if self._sync_tokens and self._sync_providers
                else []
            )
            body["groups"] = sorted(
                ({"id": g.id, "name": g.name} for g in self._groups.all()),
                key=lambda g: g["name"].casefold(),
            )
        return web.json_response(body)

    async def _create(self, request: web.Request) -> web.Response:
        """Adds a storage."""
        caller = WebAuth.caller(request, Permission.ADMINISTER)
        body = await RequestBody.parse(request, StorageRequest)
        if not body.name or not Storage.NAME.match(body.name):
            raise web.HTTPBadRequest(text="a name is lower-case letters, digits and dashes")
        if self._storages.get(body.name) is not None:
            raise web.HTTPConflict(text=f"there is already a storage called {body.name}")
        storage = await self._store(body.name, body)
        return web.json_response(self._row(storage, caller, True), status=201)

    async def _save(self, request: web.Request) -> web.Response:
        """Changes a storage's settings; its files stay as they are."""
        caller = WebAuth.caller(request, Permission.ADMINISTER)
        current = self._readable(request, caller)
        body = await RequestBody.parse(request, StorageRequest)
        storage = await self._store(current.id, body)
        return web.json_response(self._row(storage, caller, True))

    async def _delete(self, request: web.Request) -> web.Response:
        """Deletes a storage with its files and their versions, unless a knowledge
        collection reads it."""
        caller = WebAuth.caller(request, Permission.ADMINISTER)
        storage = self._readable(request, caller)
        readers = sorted(c.id for c in self._knowledge.all() if storage.id in c.storages())
        readers += [f"trigger {t.id}" for t in self._syncing(storage.id)]
        if readers:
            raise web.HTTPConflict(text=f"{storage.id} is in use: {', '.join(readers)}")
        await self._storages.delete(storage.id)
        self._remover.remove(storage.id)
        return web.json_response({"ok": True})

    async def _files_of(self, request: web.Request) -> web.Response:
        """The files and folders in a folder of the storage (`?folder=`, the top when
        empty)."""
        caller = WebAuth.caller(request, Permission.CHAT)
        storage = self._readable(request, caller)
        entries = await self._call(self._files.list(storage.id, request.query.get("folder", "")))
        return web.json_response({"entries": [e.model_dump(mode="json") for e in entries]})

    async def _download(self, request: web.Request) -> web.StreamResponse:
        """A file (`?path=`), or an earlier version of it (`&version=`); `download=1`
        always as an attachment."""
        caller = WebAuth.caller(request, Permission.CHAT)
        storage = self._readable(request, caller)
        path = self._path(request.query.get("path", ""))
        version = request.query.get("version")
        if version:
            data = await self._call(self._files.read_version(storage.id, path, version))
            entry = None
        else:
            data = None
            entry = await self._call(self._files.entry(storage.id, path))
            if entry is None or entry.folder:
                raise web.HTTPNotFound(text=f"there is no file {path}")
        headers = self._headers(path, bool(request.query.get("download")))
        if entry is not None and entry.ai_generated:
            headers["X-AI-Generated"] = "true"
        if data is not None:
            return web.Response(body=data, headers=headers)
        try:
            return web.FileResponse(self._files.file(storage.id, path), headers=headers)
        except StorageFileError as exc:
            raise web.HTTPNotFound(text=str(exc)) from exc

    async def _upload(self, request: web.Request) -> web.Response:
        """Saves the raw body as the file `?path=`; a file there already is kept as a
        version."""
        caller = WebAuth.caller(request, Permission.CHAT)
        storage = self._writable(request, caller)
        path = self._path(request.query.get("path", ""))
        data = await self._body(request)
        entry = await self._call(
            self._files.write(storage.id, path, data, StorageAuthor(user_id=caller.user.id))
        )
        return web.json_response(entry.model_dump(mode="json"), status=201)

    async def _delete_file(self, request: web.Request) -> web.Response:
        """Deletes a file (kept as a version) or an empty folder (`?path=`)."""
        caller = WebAuth.caller(request, Permission.CHAT)
        storage = self._writable(request, caller)
        await self._call(self._files.delete(storage.id, request.query.get("path", "")))
        return web.json_response({"ok": True})

    async def _make_folder(self, request: web.Request) -> web.Response:
        """Makes the folder `path`."""
        caller = WebAuth.caller(request, Permission.CHAT)
        storage = self._writable(request, caller)
        body = await RequestBody.parse(request, StorageFileRequest)
        entry = await self._call(self._files.make_folder(storage.id, body.path))
        return web.json_response(entry.model_dump(mode="json"), status=201)

    async def _move(self, request: web.Request) -> web.Response:
        """Moves or renames the file or folder `path` to `to`, with its versions."""
        caller = WebAuth.caller(request, Permission.CHAT)
        storage = self._writable(request, caller)
        body = await RequestBody.parse(request, StorageFileRequest)
        if not body.to:
            raise web.HTTPBadRequest(text="say where to: to")
        entry = await self._call(self._files.move(storage.id, body.path, body.to))
        return web.json_response(entry.model_dump(mode="json"))

    async def _versions(self, request: web.Request) -> web.Response:
        """The earlier versions of the file `?path=`, newest first; also those of a
        deleted file."""
        caller = WebAuth.caller(request, Permission.CHAT)
        storage = self._readable(request, caller)
        versions = await self._call(self._files.versions(storage.id, request.query.get("path", "")))
        return web.json_response({"versions": [v.model_dump(mode="json") for v in versions]})

    async def _restore(self, request: web.Request) -> web.Response:
        """Puts `version` back as the file `path`; what is there now becomes a
        version itself."""
        caller = WebAuth.caller(request, Permission.CHAT)
        storage = self._writable(request, caller)
        body = await RequestBody.parse(request, StorageFileRequest)
        if not body.version:
            raise web.HTTPBadRequest(text="say which version")
        entry = await self._call(
            self._files.restore(
                storage.id, body.path, body.version, StorageAuthor(user_id=caller.user.id)
            )
        )
        return web.json_response(entry.model_dump(mode="json"))

    async def _from_artifact(self, request: web.Request) -> web.Response:
        """Keeps an artifact of a conversation the caller may read (`artifact`) in
        the folder `path`, under `name` or the artifact's own file name."""
        caller = WebAuth.caller(request, Permission.CHAT)
        storage = self._writable(request, caller)
        body = await RequestBody.parse(request, StorageFileRequest)
        artifact = await self._artifacts.get(
            body.artifact or "", caller.user, caller.can(Permission.ADMINISTER)
        )
        if artifact is None:
            raise web.HTTPNotFound(text="no such artifact")
        folder = self._path(body.path, root_allowed=True)
        name = StorageWriteContent.path_for(
            (body.name or "").strip() or artifact.file_name, artifact
        )
        path = f"{folder}/{name}".lstrip("/")
        entry = await self._call(
            self._files.write(
                storage.id,
                path,
                self._content.artifact(artifact),
                StorageAuthor(
                    user_id=caller.user.id,
                    conversation_id=artifact.conversation_id,
                    ai_generated=not artifact.from_person,
                ),
            )
        )
        return web.json_response(entry.model_dump(mode="json"), status=201)

    async def _sync_now(self, request: web.Request) -> web.Response:
        """Mirrors the storage's folder now, through the trigger that syncs it."""
        caller = WebAuth.caller_any(request, Permission.ADMINISTER, Permission.MANAGE_SYNC)
        storage = self._readable(request, caller)
        if storage.sync is None:
            raise web.HTTPBadRequest(text=f"the storage {storage.id} mirrors no folder")
        syncing = self._syncing(storage.id)
        if not syncing or self._runner is None:
            raise web.HTTPConflict(
                text=f"no trigger syncs {storage.id}: make one on the Triggers page"
            )
        if self._running is not None and self._running.running(storage.id):
            raise web.HTTPConflict(text=f"a sync of {storage.id} is running already")
        task = asyncio.create_task(self._runner.run(syncing[0], started_by=TriggerRunStart.CONSOLE))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return web.json_response({"ok": True, "trigger": syncing[0].id}, status=202)

    async def _sync_check(self, request: web.Request) -> web.Response:
        """What a folder's address is read with: its service, the connectors that
        can read it (the one, or the choice), and whether a person is signed in to
        each, for the storage and sync trigger editors."""
        WebAuth.caller_any(request, Permission.ADMINISTER, Permission.MANAGE_SYNC)
        url = request.query.get("url", "")
        provider = self._sync_providers.for_url(url) if self._sync_providers else None
        if provider is None:
            return web.json_response(
                {
                    "service": None,
                    "connectors": [],
                    "problem": "the address is neither SharePoint, OneDrive nor Google Drive",
                }
            )
        names = self._sync_tokens.candidates(provider) if self._sync_tokens else []
        user_id = request.query.get("user_id")
        user = self._users.get(user_id) if self._users is not None and user_id else None
        return web.json_response(
            {
                "service": provider.label,
                "connectors": [
                    {"name": n, "signed_in": self._signed_in(n, user) if user else None}
                    for n in names
                ],
                "problem": None
                if names
                else f"no connector reads {provider.label} files: give one a sign-in with a "
                "scope that reads them",
            }
        )

    def _signed_in(self, connector: str, user: User) -> bool:
        token = self._sign_ins.of_user(connector, user.id) if self._sign_ins else None
        return token is not None and not (self._sign_ins and self._sign_ins.expired(token))

    def _syncing(self, storage: str) -> list[Trigger]:
        if self._triggers is None:
            return []
        return sorted(
            (t for t in self._triggers.all() if t.sync == storage and t.enabled),
            key=lambda t: t.id,
        )

    def _sync_row(self, storage: Storage) -> dict | None:
        if storage.sync is None:
            return None
        provider = self._sync_providers.for_url(storage.sync.url) if self._sync_providers else None
        state = self._sync_state.read(storage.id) if self._sync_state else None
        result = state.last_result if state else None
        return {
            **storage.sync.model_dump(),
            "service": provider.label if provider else None,
            "running": bool(self._running and self._running.running(storage.id)),
            "last_run_at": state.last_run_at.isoformat() if state and state.last_run_at else None,
            "last_user": state.last_user if state else None,
            "summary": result.summary() if result else None,
            "files": len(state.files) if state else 0,
            "problems": [*(result.skipped if result else []), *(result.errors if result else [])],
            "error": state.error if state else None,
            "triggers": [t.id for t in self._syncing(storage.id)],
        }

    def _check_sync(self, body: StorageRequest) -> None:
        if body.sync is None:
            return
        provider = self._sync_providers.for_url(body.sync.url) if self._sync_providers else None
        if provider is None:
            raise web.HTTPBadRequest(
                text="the folder's address is neither SharePoint, OneDrive nor Google Drive"
            )
        problem = (
            self._sync_tokens.problem(body.sync.connector, provider) if self._sync_tokens else None
        )
        if problem is not None:
            raise web.HTTPBadRequest(text=problem)

    async def _store(self, name: str, body: StorageRequest) -> Storage:
        unknown = [a for a in body.agents if self._agents.get(a) is None]
        if unknown:
            raise web.HTTPBadRequest(text=f"no such agent: {', '.join(unknown)}")
        if AgentCatalog.CONFIGURATOR in body.agents:
            raise web.HTTPBadRequest(text="the configurator is granted no storage")
        self._check_sync(body)
        storage = Storage(id=name, **body.model_dump(exclude={"name"}))
        return await self._storages.put(storage)

    def _row(self, storage: Storage, caller: WebCaller, admin: bool) -> dict:
        row = {
            "name": storage.id,
            "title": storage.title,
            "description": storage.description,
            "can_write": self._access.can_write(storage, caller.user),
            "usage": self._files.usage(storage.id),
            "max_mb": storage.max_mb,
            "knowledge": sorted(c.id for c in self._knowledge.all() if storage.id in c.storages()),
            "sync": self._sync_row(storage),
        }
        if admin:
            row |= {
                "available_to": storage.available_to,
                "writers": storage.writers,
                "agents": {a: v.value for a, v in storage.agents.items()},
            }
        return row

    def _readable(self, request: web.Request, caller: WebCaller) -> Storage:
        storage = self._access.get(request.match_info["name"])
        if storage is None or not self._access.can_read(storage, caller.user):
            raise web.HTTPNotFound(text="no such storage")
        return storage

    def _writable(self, request: web.Request, caller: WebCaller) -> Storage:
        storage = self._readable(request, caller)
        if not self._access.can_write(storage, caller.user):
            raise web.HTTPForbidden(
                text=f"{caller.user.name} may not change the storage {storage.id}"
            )
        return storage

    @staticmethod
    def _path(raw: str, root_allowed: bool = False) -> str:
        try:
            return StoragePath.of(raw, root_allowed)
        except StorageFileError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc

    @staticmethod
    async def _call(awaitable):  # type: ignore[no-untyped-def]
        try:
            return await awaitable
        except StorageFileError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc

    async def _body(self, request: web.Request) -> bytes:
        """The body, read past the server-wide limit up to `max_file_mb`."""
        limit = self._files.max_bytes()
        data = bytearray()
        async for chunk in request.content.iter_chunked(CHUNK):
            data += chunk
            if len(data) > limit:
                raise web.HTTPRequestEntityTooLarge(max_size=limit, actual_size=len(data))
        return bytes(data)

    @staticmethod
    def _headers(path: str, download: bool) -> dict[str, str]:
        suffix = PurePosixPath(path).suffix.lower()
        name = StoragePath.name(path)
        headers = {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "SAMEORIGIN",
            "Cache-Control": "private, no-store",
            "Content-Security-Policy": HTML_CSP if suffix in HTML else TEXT_CSP,
        }
        if suffix in HTML and not download:
            headers["Content-Type"] = "text/html; charset=utf-8"
        elif suffix in INLINE and not download:
            guessed = mimetypes.guess_type(name)[0] or "text/plain"
            headers["Content-Type"] = (
                guessed if guessed.startswith("image/") else "text/plain; charset=utf-8"
            )
        else:
            headers["Content-Type"] = mimetypes.guess_type(name)[0] or "application/octet-stream"
            headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(name)}"
        return headers

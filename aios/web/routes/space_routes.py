import mimetypes
from pathlib import PurePosixPath
from urllib.parse import quote

from aiohttp import web

from aios.agents.agent_catalog import AgentCatalog
from aios.entities.knowledge.knowledge_collection import KnowledgeCollection
from aios.entities.spaces.space import Space
from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.spaces.readable_artifacts import ReadableArtifacts
from aios.spaces.space_access import SpaceAccess
from aios.spaces.space_author import SpaceAuthor
from aios.spaces.space_data_remover import SpaceDataRemover
from aios.spaces.space_file_error import SpaceFileError
from aios.spaces.space_files import SpaceFiles
from aios.spaces.space_path import SpacePath
from aios.storage.collection import Collection
from aios.tools.space_write_content import SpaceWriteContent
from aios.web.request_body import RequestBody
from aios.web.routes.artifact_routes import HTML_CSP, TEXT_CSP
from aios.web.space_file_request import SpaceFileRequest
from aios.web.space_request import SpaceRequest
from aios.web.web_auth import WebAuth
from aios.web.web_caller import WebCaller
from aios.web.web_routes import WebRoutes

CHUNK = 256 * 1024
INLINE = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".txt", ".md", ".markdown", ".csv", ".json"}
HTML = {".html", ".htm"}


class SpaceRoutes(WebRoutes):
    """Spaces and their files. Administrators make and change spaces; anyone with
    the chat permission sees the spaces available to them, and changes the files of
    those they are a writer of (`SpaceAccess`). A space someone may not read answers
    as if it did not exist.

    A file is served as an attachment unless it is a picture, text or Markdown
    (shown as text) or HTML, which runs sandboxed like an artifact (`HTML_CSP`).
    A space a knowledge collection reads is not deleted."""

    def __init__(
        self,
        spaces: Collection[Space],
        access: SpaceAccess,
        files: SpaceFiles,
        agents: AgentCatalog,
        groups: Collection[Group],
        knowledge: Collection[KnowledgeCollection],
        artifacts: ReadableArtifacts,
        content: SpaceWriteContent,
        remover: SpaceDataRemover,
    ) -> None:
        self._remover = remover
        self._spaces = spaces
        self._access = access
        self._files = files
        self._agents = agents
        self._groups = groups
        self._knowledge = knowledge
        self._artifacts = artifacts
        self._content = content

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/spaces", self._list)
        app.router.add_post("/api/spaces", self._create)
        app.router.add_put("/api/spaces/{name}", self._save)
        app.router.add_delete("/api/spaces/{name}", self._delete)
        app.router.add_get("/api/spaces/{name}/files", self._files_of)
        app.router.add_get("/api/spaces/{name}/file", self._download)
        app.router.add_put("/api/spaces/{name}/file", self._upload)
        app.router.add_delete("/api/spaces/{name}/file", self._delete_file)
        app.router.add_post("/api/spaces/{name}/folders", self._make_folder)
        app.router.add_post("/api/spaces/{name}/move", self._move)
        app.router.add_get("/api/spaces/{name}/versions", self._versions)
        app.router.add_post("/api/spaces/{name}/restore", self._restore)
        app.router.add_post("/api/spaces/{name}/from-artifact", self._from_artifact)

    async def _list(self, request: web.Request) -> web.Response:
        """The spaces available to the caller, with whether they may change each;
        administrators also get each space's settings and what the editor offers."""
        caller = WebAuth.caller(request, Permission.CHAT)
        admin = caller.can(Permission.ADMINISTER)
        body: dict = {
            "spaces": [self._row(s, caller, admin) for s in self._access.readable_by(caller.user)],
            "max_file_mb": self._files.max_bytes() // 1024**2,
            "administrator": admin,
        }
        if admin:
            body["agents"] = [a.id for a in self._agents.all() if a.id != AgentCatalog.CONFIGURATOR]
            body["groups"] = sorted(
                ({"id": g.id, "name": g.name} for g in self._groups.all()),
                key=lambda g: g["name"].casefold(),
            )
        return web.json_response(body)

    async def _create(self, request: web.Request) -> web.Response:
        """Adds a space."""
        caller = WebAuth.caller(request, Permission.ADMINISTER)
        body = await RequestBody.parse(request, SpaceRequest)
        if not body.name or not Space.NAME.match(body.name):
            raise web.HTTPBadRequest(text="a name is lower-case letters, digits and dashes")
        if self._spaces.get(body.name) is not None:
            raise web.HTTPConflict(text=f"there is already a space called {body.name}")
        space = await self._store(body.name, body)
        return web.json_response(self._row(space, caller, True), status=201)

    async def _save(self, request: web.Request) -> web.Response:
        """Changes a space's settings; its files stay as they are."""
        caller = WebAuth.caller(request, Permission.ADMINISTER)
        current = self._readable(request, caller)
        body = await RequestBody.parse(request, SpaceRequest)
        space = await self._store(current.id, body)
        return web.json_response(self._row(space, caller, True))

    async def _delete(self, request: web.Request) -> web.Response:
        """Deletes a space with its files and their versions, unless a knowledge
        collection reads it."""
        caller = WebAuth.caller(request, Permission.ADMINISTER)
        space = self._readable(request, caller)
        readers = sorted(c.id for c in self._knowledge.all() if space.id in c.spaces())
        if readers:
            raise web.HTTPConflict(
                text=f"knowledge collections read {space.id}: {', '.join(readers)}"
            )
        await self._spaces.delete(space.id)
        self._remover.remove(space.id)
        return web.json_response({"ok": True})

    async def _files_of(self, request: web.Request) -> web.Response:
        """The files and folders in a folder of the space (`?folder=`, the top when
        empty)."""
        caller = WebAuth.caller(request, Permission.CHAT)
        space = self._readable(request, caller)
        entries = await self._call(self._files.list(space.id, request.query.get("folder", "")))
        return web.json_response({"entries": [e.model_dump(mode="json") for e in entries]})

    async def _download(self, request: web.Request) -> web.StreamResponse:
        """A file (`?path=`), or an earlier version of it (`&version=`); `download=1`
        always as an attachment."""
        caller = WebAuth.caller(request, Permission.CHAT)
        space = self._readable(request, caller)
        path = self._path(request.query.get("path", ""))
        version = request.query.get("version")
        if version:
            data = await self._call(self._files.read_version(space.id, path, version))
            entry = None
        else:
            data = None
            entry = await self._call(self._files.entry(space.id, path))
            if entry is None or entry.folder:
                raise web.HTTPNotFound(text=f"there is no file {path}")
        headers = self._headers(path, bool(request.query.get("download")))
        if entry is not None and entry.ai_generated:
            headers["X-AI-Generated"] = "true"
        if data is not None:
            return web.Response(body=data, headers=headers)
        try:
            return web.FileResponse(self._files.file(space.id, path), headers=headers)
        except SpaceFileError as exc:
            raise web.HTTPNotFound(text=str(exc)) from exc

    async def _upload(self, request: web.Request) -> web.Response:
        """Saves the raw body as the file `?path=`; a file there already is kept as a
        version."""
        caller = WebAuth.caller(request, Permission.CHAT)
        space = self._writable(request, caller)
        path = self._path(request.query.get("path", ""))
        data = await self._body(request)
        entry = await self._call(
            self._files.write(space.id, path, data, SpaceAuthor(user_id=caller.user.id))
        )
        return web.json_response(entry.model_dump(mode="json"), status=201)

    async def _delete_file(self, request: web.Request) -> web.Response:
        """Deletes a file (kept as a version) or an empty folder (`?path=`)."""
        caller = WebAuth.caller(request, Permission.CHAT)
        space = self._writable(request, caller)
        await self._call(self._files.delete(space.id, request.query.get("path", "")))
        return web.json_response({"ok": True})

    async def _make_folder(self, request: web.Request) -> web.Response:
        """Makes the folder `path`."""
        caller = WebAuth.caller(request, Permission.CHAT)
        space = self._writable(request, caller)
        body = await RequestBody.parse(request, SpaceFileRequest)
        entry = await self._call(self._files.make_folder(space.id, body.path))
        return web.json_response(entry.model_dump(mode="json"), status=201)

    async def _move(self, request: web.Request) -> web.Response:
        """Moves or renames the file or folder `path` to `to`, with its versions."""
        caller = WebAuth.caller(request, Permission.CHAT)
        space = self._writable(request, caller)
        body = await RequestBody.parse(request, SpaceFileRequest)
        if not body.to:
            raise web.HTTPBadRequest(text="say where to: to")
        entry = await self._call(self._files.move(space.id, body.path, body.to))
        return web.json_response(entry.model_dump(mode="json"))

    async def _versions(self, request: web.Request) -> web.Response:
        """The earlier versions of the file `?path=`, newest first; also those of a
        deleted file."""
        caller = WebAuth.caller(request, Permission.CHAT)
        space = self._readable(request, caller)
        versions = await self._call(self._files.versions(space.id, request.query.get("path", "")))
        return web.json_response({"versions": [v.model_dump(mode="json") for v in versions]})

    async def _restore(self, request: web.Request) -> web.Response:
        """Puts `version` back as the file `path`; what is there now becomes a
        version itself."""
        caller = WebAuth.caller(request, Permission.CHAT)
        space = self._writable(request, caller)
        body = await RequestBody.parse(request, SpaceFileRequest)
        if not body.version:
            raise web.HTTPBadRequest(text="say which version")
        entry = await self._call(
            self._files.restore(
                space.id, body.path, body.version, SpaceAuthor(user_id=caller.user.id)
            )
        )
        return web.json_response(entry.model_dump(mode="json"))

    async def _from_artifact(self, request: web.Request) -> web.Response:
        """Keeps an artifact of a conversation the caller may read (`artifact`) in
        the folder `path`, under `name` or the artifact's own file name."""
        caller = WebAuth.caller(request, Permission.CHAT)
        space = self._writable(request, caller)
        body = await RequestBody.parse(request, SpaceFileRequest)
        artifact = await self._artifacts.get(
            body.artifact or "", caller.user, caller.can(Permission.ADMINISTER)
        )
        if artifact is None:
            raise web.HTTPNotFound(text="no such artifact")
        folder = self._path(body.path, root_allowed=True)
        name = SpaceWriteContent.path_for((body.name or "").strip() or artifact.file_name, artifact)
        path = f"{folder}/{name}".lstrip("/")
        entry = await self._call(
            self._files.write(
                space.id,
                path,
                self._content.artifact(artifact),
                SpaceAuthor(
                    user_id=caller.user.id,
                    conversation_id=artifact.conversation_id,
                    ai_generated=not artifact.from_person,
                ),
            )
        )
        return web.json_response(entry.model_dump(mode="json"), status=201)

    async def _store(self, name: str, body: SpaceRequest) -> Space:
        unknown = [a for a in body.agents if self._agents.get(a) is None]
        if unknown:
            raise web.HTTPBadRequest(text=f"no such agent: {', '.join(unknown)}")
        if AgentCatalog.CONFIGURATOR in body.agents:
            raise web.HTTPBadRequest(text="the configurator is granted no space")
        space = Space(id=name, **body.model_dump(exclude={"name"}))
        return await self._spaces.put(space)

    def _row(self, space: Space, caller: WebCaller, admin: bool) -> dict:
        row = {
            "name": space.id,
            "title": space.title,
            "description": space.description,
            "can_write": self._access.can_write(space, caller.user),
            "usage": self._files.usage(space.id),
            "max_mb": space.max_mb,
            "knowledge": sorted(c.id for c in self._knowledge.all() if space.id in c.spaces()),
        }
        if admin:
            row |= {
                "available_to": space.available_to,
                "writers": space.writers,
                "agents": {a: v.value for a, v in space.agents.items()},
            }
        return row

    def _readable(self, request: web.Request, caller: WebCaller) -> Space:
        space = self._access.get(request.match_info["name"])
        if space is None or not self._access.can_read(space, caller.user):
            raise web.HTTPNotFound(text="no such space")
        return space

    def _writable(self, request: web.Request, caller: WebCaller) -> Space:
        space = self._readable(request, caller)
        if not self._access.can_write(space, caller.user):
            raise web.HTTPForbidden(text=f"{caller.user.name} may not change the space {space.id}")
        return space

    @staticmethod
    def _path(raw: str, root_allowed: bool = False) -> str:
        try:
            return SpacePath.of(raw, root_allowed)
        except SpaceFileError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc

    @staticmethod
    async def _call(awaitable):  # type: ignore[no-untyped-def]
        try:
            return await awaitable
        except SpaceFileError as exc:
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
        name = SpacePath.name(path)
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

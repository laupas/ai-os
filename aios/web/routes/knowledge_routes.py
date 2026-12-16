from collections.abc import Callable

from aiohttp import web

from aios.agents.agent_catalog import AgentCatalog
from aios.entities.embeds.embed import Embed
from aios.entities.knowledge.index_state import IndexState
from aios.entities.knowledge.knowledge_collection import KnowledgeCollection
from aios.entities.knowledge.path_source import PathSource
from aios.entities.knowledge.upload_source import UploadSource
from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.knowledge.embedder import Embedder
from aios.knowledge.extractor_registry import ExtractorRegistry
from aios.knowledge.knowledge_file_error import KnowledgeFileError
from aios.knowledge.knowledge_files import KnowledgeFiles
from aios.knowledge.knowledge_reindex_job import KnowledgeReindexJob
from aios.knowledge.knowledge_search import KnowledgeSearch
from aios.knowledge.knowledge_status_file import KnowledgeStatusFile
from aios.knowledge.path_source_reader import PathSourceReader
from aios.storage.collection import Collection
from aios.web.knowledge_request import KnowledgeRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes

CHUNK = 256 * 1024


class KnowledgeRoutes(WebRoutes):
    """Knowledge collections, for administrators only: a collection decides which
    agents read which documents for whom.

    A collection is a file in the configuration repository and applies at once;
    saving one, or uploading or deleting a file, starts indexing. Its uploads and
    index are in the data dir and go with it when it is deleted; one an embedded
    chat answers from is not deleted.
    """

    def __init__(
        self,
        collections: Collection[KnowledgeCollection],
        agents: AgentCatalog,
        groups: Collection[Group],
        embeds: Collection[Embed],
        files: KnowledgeFiles,
        status: KnowledgeStatusFile,
        job: KnowledgeReindexJob,
        search: KnowledgeSearch,
        paths: PathSourceReader,
        extractors: ExtractorRegistry,
        embedder: Embedder,
        max_bytes: Callable[[], int],
    ) -> None:
        self._collections = collections
        self._agents = agents
        self._groups = groups
        self._embeds = embeds
        self._files = files
        self._status = status
        self._job = job
        self._search = search
        self._paths = paths
        self._extractors = extractors
        self._embedder = embedder
        self._max_bytes = max_bytes

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/knowledge", self._list)
        app.router.add_post("/api/knowledge", self._create)
        app.router.add_put("/api/knowledge/{name}", self._save)
        app.router.add_delete("/api/knowledge/{name}", self._delete)
        app.router.add_post("/api/knowledge/{name}/reindex", self._reindex)
        app.router.add_get("/api/knowledge/{name}/search", self._try_search)
        app.router.add_get("/api/knowledge/{name}/files", self._file_list)
        app.router.add_post("/api/knowledge/{name}/files", self._upload)
        app.router.add_get("/api/knowledge/{name}/files/{file}", self._download)
        app.router.add_delete("/api/knowledge/{name}/files/{file}", self._delete_file)

    async def _list(self, request: web.Request) -> web.Response:
        """The collections with their index's state, and what the editor offers."""
        WebAuth.caller(request, Permission.ADMINISTER)
        collections = sorted(self._collections.all(), key=lambda c: c.id)
        return web.json_response(
            {
                "collections": [self._row(c) for c in collections],
                "agents": [a.id for a in self._agents.all() if a.id != AgentCatalog.CONFIGURATOR],
                "groups": sorted(
                    ({"id": g.id, "name": g.name} for g in self._groups.all()),
                    key=lambda g: g["name"].casefold(),
                ),
                "extensions": self._extractors.extensions,
                "max_file_mb": self._max_bytes() // 1024**2,
                "embedding": {
                    "model": self._embedder.model_id(),
                    "available": self._embedder.is_available(),
                },
            }
        )

    async def _create(self, request: web.Request) -> web.Response:
        """Adds a collection and starts indexing it."""
        WebAuth.caller(request, Permission.ADMINISTER)
        body = await RequestBody.parse(request, KnowledgeRequest)
        if not body.name or not KnowledgeCollection.NAME.match(body.name):
            raise web.HTTPBadRequest(text="a name is lower-case letters, digits and dashes")
        if self._collections.get(body.name) is not None:
            raise web.HTTPConflict(text=f"there is already a collection called {body.name}")
        collection = await self._store(body.name, body)
        self._job.reindex_now(collection)
        return web.json_response(self._row(collection), status=201)

    async def _save(self, request: web.Request) -> web.Response:
        """Changes a collection; indexes it again when its sources changed."""
        WebAuth.caller(request, Permission.ADMINISTER)
        current = self._existing(request)
        body = await RequestBody.parse(request, KnowledgeRequest)
        collection = await self._store(current.id, body)
        if collection.sources != current.sources or (collection.enabled and not current.enabled):
            self._job.reindex_now(collection)
        return web.json_response(self._row(collection))

    async def _delete(self, request: web.Request) -> web.Response:
        """Deletes a collection with its uploads and index, unless an embedded chat
        answers from it."""
        WebAuth.caller(request, Permission.ADMINISTER)
        collection = self._existing(request)
        bound = sorted(e.id for e in self._embeds.all() if collection.id in e.knowledge)
        if bound:
            raise web.HTTPConflict(
                text=f"embedded chats answer from {collection.id}: {', '.join(bound)}"
            )
        await self._collections.delete(collection.id)
        await self._job.remove(collection.id)
        return web.json_response({"ok": True})

    async def _reindex(self, request: web.Request) -> web.Response:
        """Looks for changed files at once, without waiting for the schedule."""
        WebAuth.caller(request, Permission.ADMINISTER)
        collection = self._existing(request)
        self._job.reindex_now(collection)
        return web.json_response(self._row(collection))

    async def _try_search(self, request: web.Request) -> web.Response:
        """What an agent would find for `q`: to try a collection out. Re-ranked when
        chosen, so it shows what agents get; that cost belongs to no turn and is not
        on the Usage page (a few tenths of a cent per search)."""
        WebAuth.caller(request, Permission.ADMINISTER)
        collection = self._existing(request)
        query = request.query.get("q", "").strip()
        if not query:
            raise web.HTTPBadRequest(text="give a query: ?q=")
        result = await self._search.search(collection.id, query, 10)
        return web.json_response(
            {
                "keyword_only": result.keyword_only,
                "reranked": result.reranked,
                "rerank_error": result.rerank_error,
                "rerank_usd": result.rerank_usd,
                "hits": [
                    {
                        **h.chunk.model_dump(exclude={"id"}),
                        "by_keyword": h.by_keyword,
                        "by_meaning": h.by_meaning,
                    }
                    for h in result.hits
                ],
            }
        )

    async def _file_list(self, request: web.Request) -> web.Response:
        """The files uploaded to a collection."""
        WebAuth.caller(request, Permission.ADMINISTER)
        collection = self._existing(request)
        return web.json_response(
            {"files": [f.model_dump(mode="json") for f in self._files.list(collection.id)]}
        )

    async def _upload(self, request: web.Request) -> web.Response:
        """Adds a file, sent as the raw body with its name in `?name=`; the same
        name again replaces it. Indexing starts at once."""
        WebAuth.caller(request, Permission.ADMINISTER)
        collection = self._existing(request)
        if collection.upload_source() is None:
            raise web.HTTPConflict(text=f"{collection.id} takes no uploads: add an upload source")
        name = request.query.get("name", "")
        data = await self._body(request)
        try:
            uploaded = self._files.save(collection.id, name, data)
        except KnowledgeFileError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc
        self._job.reindex_now(collection)
        return web.json_response(uploaded.model_dump(mode="json"), status=201)

    async def _download(self, request: web.Request) -> web.StreamResponse:
        """An uploaded file, as a download."""
        WebAuth.caller(request, Permission.ADMINISTER)
        collection = self._existing(request)
        try:
            path = self._files.path(collection.id, request.match_info["file"])
        except KnowledgeFileError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc
        if not path.is_file():
            raise web.HTTPNotFound(text="no such file")
        return web.FileResponse(
            path,
            headers={
                "Content-Type": "application/octet-stream",
                "Content-Disposition": "attachment",
                "X-Content-Type-Options": "nosniff",
            },
        )

    async def _delete_file(self, request: web.Request) -> web.Response:
        """Deletes an uploaded file; its passages go with the next indexing, which
        starts at once."""
        WebAuth.caller(request, Permission.ADMINISTER)
        collection = self._existing(request)
        try:
            self._files.delete(collection.id, request.match_info["file"])
        except KnowledgeFileError as exc:
            raise web.HTTPNotFound(text=str(exc)) from exc
        self._job.reindex_now(collection)
        return web.json_response({"ok": True})

    async def _store(self, name: str, body: KnowledgeRequest) -> KnowledgeCollection:
        unknown = [a for a in body.agents if self._agents.get(a) is None]
        if unknown:
            raise web.HTTPBadRequest(text=f"no such agent: {', '.join(unknown)}")
        if AgentCatalog.CONFIGURATOR in body.agents:
            raise web.HTTPBadRequest(text="the configurator is granted no knowledge")
        uploads = [s for s in body.sources if isinstance(s, UploadSource)]
        if len(uploads) > 1:
            raise web.HTTPBadRequest(text="one upload source is enough")
        for source in body.sources:
            if isinstance(source, PathSource):
                problem = self._paths.problem(source.path)
                if problem is not None:
                    raise web.HTTPBadRequest(text=problem)
            base = source.link_base
            if base and not base.lower().startswith(("https://", "http://")):
                raise web.HTTPBadRequest(text=f"a link base is an http(s) address: {base}")
        collection = KnowledgeCollection(
            id=name,
            **body.model_dump(exclude={"name", "agents", "sources"}),
            agents=sorted(set(body.agents)),
            sources=body.sources,
        )
        return await self._collections.put(collection)

    async def _body(self, request: web.Request) -> bytes:
        """The body, read past the server-wide limit up to `max_file_mb`."""
        limit = self._max_bytes()
        data = bytearray()
        async for chunk in request.content.iter_chunked(CHUNK):
            data += chunk
            if len(data) > limit:
                raise web.HTTPRequestEntityTooLarge(max_size=limit, actual_size=len(data))
        return bytes(data)

    def _row(self, collection: KnowledgeCollection) -> dict:
        status = self._status.read(collection.id)
        indexing = self._job.queued(collection.id) or status.state is IndexState.INDEXING
        return {
            **collection.model_dump(mode="json", exclude={"id"}),
            "name": collection.id,
            "status": status.model_dump(mode="json"),
            "indexing": indexing,
            "files": len(self._files.list(collection.id)),
            "embeds": sorted(e.id for e in self._embeds.all() if collection.id in e.knowledge),
        }

    def _existing(self, request: web.Request) -> KnowledgeCollection:
        collection = self._collections.get(request.match_info["name"])
        if collection is None:
            raise web.HTTPNotFound(text="no such knowledge collection")
        return collection

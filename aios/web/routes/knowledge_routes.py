from aiohttp import web

from aios.agents.agent_catalog import AgentCatalog
from aios.entities.embeds.embed import Embed
from aios.entities.knowledge.index_state import IndexState
from aios.entities.knowledge.knowledge_collection import KnowledgeCollection
from aios.entities.knowledge.path_source import PathSource
from aios.entities.knowledge.storage_source import StorageSource
from aios.entities.storages.storage import Storage
from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.knowledge.embedder import Embedder
from aios.knowledge.extractor_registry import ExtractorRegistry
from aios.knowledge.knowledge_reindex_job import KnowledgeReindexJob
from aios.knowledge.knowledge_search import KnowledgeSearch
from aios.knowledge.knowledge_status_file import KnowledgeStatusFile
from aios.knowledge.path_source_reader import PathSourceReader
from aios.storage.collection import Collection
from aios.users.audience import Audience
from aios.web.knowledge_request import KnowledgeRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_caller import WebCaller
from aios.web.web_routes import WebRoutes


class KnowledgeRoutes(WebRoutes):
    """Knowledge collections, for `manage_knowledge`: a collection decides which
    agents read which documents for whom. Whoever does not administer sees, changes
    and searches only collections that read nothing but storages available to them,
    and makes only such collections: a folder on the server, or a storage they may
    not read, would show them files they may not see.

    A collection is a file in the configuration repository and applies at once;
    saving one starts indexing, and so does any change to a storage it reads. Its
    index is in the data dir and goes with it when it is deleted; one an embedded
    chat answers from is not deleted. It may be available to no one the storages it
    reads are not available to.
    """

    def __init__(
        self,
        collections: Collection[KnowledgeCollection],
        agents: AgentCatalog,
        groups: Collection[Group],
        embeds: Collection[Embed],
        storages: Collection[Storage],
        status: KnowledgeStatusFile,
        job: KnowledgeReindexJob,
        search: KnowledgeSearch,
        paths: PathSourceReader,
        extractors: ExtractorRegistry,
        embedder: Embedder,
        audience: Audience | None = None,
    ) -> None:
        self._audience = audience
        self._collections = collections
        self._agents = agents
        self._groups = groups
        self._embeds = embeds
        self._storages = storages
        self._status = status
        self._job = job
        self._search = search
        self._paths = paths
        self._extractors = extractors
        self._embedder = embedder

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/knowledge", self._list)
        app.router.add_post("/api/knowledge", self._create)
        app.router.add_put("/api/knowledge/{name}", self._save)
        app.router.add_delete("/api/knowledge/{name}", self._delete)
        app.router.add_post("/api/knowledge/{name}/reindex", self._reindex)
        app.router.add_get("/api/knowledge/{name}/search", self._try_search)

    async def _list(self, request: web.Request) -> web.Response:
        """The collections with their index's state, and what the editor offers."""
        caller = WebAuth.caller(request, Permission.MANAGE_KNOWLEDGE)
        collections = sorted(
            (c for c in self._collections.all() if self._may_handle(caller, c)),
            key=lambda c: c.id,
        )
        return web.json_response(
            {
                "collections": [self._row(c) for c in collections],
                "agents": [a.id for a in self._agents.all() if a.id != AgentCatalog.CONFIGURATOR],
                "groups": sorted(
                    ({"id": g.id, "name": g.name} for g in self._groups.all()),
                    key=lambda g: g["name"].casefold(),
                ),
                "storages": sorted(
                    (
                        {"id": sp.id, "title": sp.title, "available_to": sp.available_to}
                        for sp in self._storages.all()
                        if self._may_read(caller, sp)
                    ),
                    key=lambda sp: sp["id"],
                ),
                "extensions": self._extractors.extensions,
                "folders": caller.can(Permission.ADMINISTER),
                "embedding": {
                    "model": self._embedder.model_id(),
                    "available": self._embedder.is_available(),
                },
            }
        )

    async def _create(self, request: web.Request) -> web.Response:
        """Adds a collection and starts indexing it."""
        caller = WebAuth.caller(request, Permission.MANAGE_KNOWLEDGE)
        body = await RequestBody.parse(request, KnowledgeRequest)
        self._may_use_sources(caller, body)
        if not body.name or not KnowledgeCollection.NAME.match(body.name):
            raise web.HTTPBadRequest(text="a name is lower-case letters, digits and dashes")
        if self._collections.get(body.name) is not None:
            raise web.HTTPConflict(text=f"there is already a collection called {body.name}")
        collection = await self._store(body.name, body)
        self._job.reindex_now(collection)
        return web.json_response(self._row(collection), status=201)

    async def _save(self, request: web.Request) -> web.Response:
        """Changes a collection; indexes it again when its sources changed."""
        caller = WebAuth.caller(request, Permission.MANAGE_KNOWLEDGE)
        current = self._existing(request, caller)
        body = await RequestBody.parse(request, KnowledgeRequest)
        self._may_use_sources(caller, body)
        collection = await self._store(current.id, body)
        if collection.sources != current.sources or (collection.enabled and not current.enabled):
            self._job.reindex_now(collection)
        return web.json_response(self._row(collection))

    async def _delete(self, request: web.Request) -> web.Response:
        """Deletes a collection with its index, unless an embedded chat answers from
        it. The storages it read keep their files."""
        caller = WebAuth.caller(request, Permission.MANAGE_KNOWLEDGE)
        collection = self._existing(request, caller)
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
        caller = WebAuth.caller(request, Permission.MANAGE_KNOWLEDGE)
        collection = self._existing(request, caller)
        self._job.reindex_now(collection)
        return web.json_response(self._row(collection))

    async def _try_search(self, request: web.Request) -> web.Response:
        """What an agent would find for `q`: to try a collection out. Re-ranked when
        chosen, so it shows what agents get; that cost belongs to no turn and is not
        on the Usage page (a few tenths of a cent per search)."""
        caller = WebAuth.caller(request, Permission.MANAGE_KNOWLEDGE)
        collection = self._existing(request, caller)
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

    async def _store(self, name: str, body: KnowledgeRequest) -> KnowledgeCollection:
        unknown = [a for a in body.agents if self._agents.get(a) is None]
        if unknown:
            raise web.HTTPBadRequest(text=f"no such agent: {', '.join(unknown)}")
        if AgentCatalog.CONFIGURATOR in body.agents:
            raise web.HTTPBadRequest(text="the configurator is granted no knowledge")
        for source in body.sources:
            if isinstance(source, StorageSource):
                problem = self._storage_problem(source, body.available_to)
                if problem is not None:
                    raise web.HTTPBadRequest(text=problem)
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

    def _row(self, collection: KnowledgeCollection) -> dict:
        status = self._status.read(collection.id)
        indexing = self._job.queued(collection.id) or status.state is IndexState.INDEXING
        return {
            **collection.model_dump(mode="json", exclude={"id"}),
            "name": collection.id,
            "status": status.model_dump(mode="json"),
            "indexing": indexing,
            "embeds": sorted(e.id for e in self._embeds.all() if collection.id in e.knowledge),
        }

    def _storage_problem(self, source: StorageSource, available_to: list[str] | None) -> str | None:
        """Why the collection cannot read `source`: the storage must exist, and the
        collection be available to no one beyond the storage's readers."""
        storage = self._storages.get(source.storage)
        if storage is None:
            return f"there is no storage called {source.storage}"
        readers = set(storage.available_to or [])
        if "everyone" in readers:
            return None
        wider = sorted(set(available_to or []) - readers)
        if wider:
            return (
                f"the storage {storage.id} is not available to {', '.join(wider)}: "
                "the collection may be available only to those who may read it"
            )
        return None

    def _existing(self, request: web.Request, caller: WebCaller) -> KnowledgeCollection:
        collection = self._collections.get(request.match_info["name"])
        if collection is None or not self._may_handle(caller, collection):
            raise web.HTTPNotFound(text="no such knowledge collection")
        return collection

    def _may_handle(self, caller: WebCaller, collection: KnowledgeCollection) -> bool:
        """Whether every source of the collection is a storage the caller may read."""
        return caller.can(Permission.ADMINISTER) or all(
            isinstance(s, StorageSource) and self._may_read(caller, self._storages.get(s.storage))
            for s in collection.sources
        )

    def _may_use_sources(self, caller: WebCaller, body: KnowledgeRequest) -> None:
        if caller.can(Permission.ADMINISTER):
            return
        for source in body.sources:
            if not isinstance(source, StorageSource):
                raise web.HTTPForbidden(text="a folder on the server needs an administrator")
            if not self._may_read(caller, self._storages.get(source.storage)):
                raise web.HTTPForbidden(
                    text=f"the storage {source.storage} is not available to you"
                )

    def _may_read(self, caller: WebCaller, storage: Storage | None) -> bool:
        if storage is None:
            return False
        if caller.can(Permission.ADMINISTER):
            return True
        return self._audience is not None and self._audience.includes(
            caller.user, storage.available_to
        )

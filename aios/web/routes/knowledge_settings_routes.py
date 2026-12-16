import time

from aiohttp import web

from aios.agents.catalog_error import CatalogError
from aios.entities.users.permission import Permission
from aios.knowledge.embedding_models import EmbeddingModels
from aios.knowledge.embedding_provider import EmbeddingProvider
from aios.knowledge.knowledge_settings import KnowledgeSettings as K
from aios.knowledge.local_embedder import LocalEmbedder
from aios.knowledge.selected_embedder import SelectedEmbedder
from aios.transcription.local_model_error import LocalModelError
from aios.variables.variable_catalog import VariableCatalog
from aios.variables.variable_resolver import VariableResolver
from aios.web.channel_settings_request import ChannelSettingsRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes

LABELS = {
    K.PROVIDER: "service",
    K.LOCAL_MODEL: "local model",
    K.OPENAI_KEY: "OpenAI key",
    K.OPENAI_MODEL: "OpenAI model",
    K.AZURE_ENDPOINT: "Azure OpenAI endpoint",
    K.AZURE_KEY: "Azure OpenAI key",
    K.AZURE_DEPLOYMENT: "Azure OpenAI deployment",
    K.VOYAGE_KEY: "Voyage AI key",
    K.VOYAGE_MODEL: "Voyage AI model",
    K.RERANK: "re-ranking",
    K.RERANK_MODEL: "re-ranking model",
}
MISSING = {
    EmbeddingProvider.LOCAL: "the local model is not downloaded",
    EmbeddingProvider.OPENAI: "no OpenAI key is set",
    EmbeddingProvider.AZURE: "endpoint, key and deployment are not all set",
    EmbeddingProvider.VOYAGE: "no Voyage AI key is set",
}
RERANK_CHOICES = {K.RERANK_ON, K.RERANK_OFF}


class KnowledgeSettingsRoutes(WebRoutes):
    """Settings → Knowledge: who turns passages into vectors for knowledge search (a
    model inside the container, OpenAI, Azure OpenAI or Voyage AI), whether Claude
    re-ranks what a search found, as Variables (keys encrypted) with the
    environment as fallback; and the local models, downloaded into the data dir and
    deleted from here. Another model makes every collection
    index again by itself. Administrators only."""

    def __init__(
        self,
        variables: VariableCatalog,
        resolver: VariableResolver,
        settings: K,
        embedder: SelectedEmbedder,
        models: EmbeddingModels,
        local: LocalEmbedder,
    ) -> None:
        self._variables = variables
        self._resolver = resolver
        self._settings = settings
        self._embedder = embedder
        self._models = models
        self._local = local

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/settings/knowledge", self._read)
        app.router.add_put("/api/settings/knowledge", self._save)
        app.router.add_post("/api/settings/knowledge/check", self._check)
        app.router.add_post("/api/settings/knowledge/models/{name}", self._download)
        app.router.add_delete("/api/settings/knowledge/models/{name}", self._delete)

    async def _read(self, request: web.Request) -> web.Response:
        """The embedding service, its settings and the local models."""
        WebAuth.caller(request, Permission.ADMINISTER)
        return web.json_response(self._state())

    async def _save(self, request: web.Request) -> web.Response:
        """Saves the given settings; a value left out keeps what it was."""
        caller = WebAuth.caller(request, Permission.ADMINISTER)
        body = await RequestBody.parse(request, ChannelSettingsRequest)
        unknown = sorted(set(body.values) - set(LABELS))
        if unknown:
            raise web.HTTPBadRequest(text=f"knowledge has no {', '.join(unknown)}")
        values = {name: value.strip() for name, value in body.values.items() if value.strip()}
        provider = values.get(K.PROVIDER)
        if provider is not None and provider not in set(EmbeddingProvider):
            raise web.HTTPBadRequest(text=f"there is no embedding service {provider!r}")
        rerank = values.get(K.RERANK)
        if rerank is not None and rerank not in RERANK_CHOICES:
            raise web.HTTPBadRequest(text=f"re-ranking is {' or '.join(sorted(RERANK_CHOICES))}")
        try:
            if K.LOCAL_MODEL in values:
                self._models.spec(values[K.LOCAL_MODEL])
        except LocalModelError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc
        for name, value in values.items():
            try:
                await self._variables.save(
                    name,
                    value,
                    name in K.SECRET,
                    False,
                    f"Knowledge: {LABELS[name]}",
                    caller.user.name,
                )
            except CatalogError as exc:
                raise web.HTTPBadRequest(text=str(exc)) from exc
        return web.json_response(self._state())

    async def _check(self, request: web.Request) -> web.Response:
        """Embeds one sentence with what is saved: proves the service answers, and
        how long it takes."""
        WebAuth.caller(request, Permission.ADMINISTER)
        embedder = self._embedder.current()
        if not embedder.is_available():
            return web.json_response({"ok": False, "detail": MISSING[self._settings.provider()]})
        started = time.monotonic()
        try:
            vector = await embedder.query("Which steps does a deviation go through?")
        except Exception as exc:  # noqa: BLE001 - whatever failed is what the admin needs to see
            return web.json_response({"ok": False, "detail": str(exc)[:300]})
        seconds = time.monotonic() - started
        return web.json_response(
            {
                "ok": True,
                "detail": f"works: {len(vector)} dimensions, answered in {seconds:.1f} s",
            }
        )

    async def _download(self, request: web.Request) -> web.Response:
        """Starts downloading a local model."""
        WebAuth.caller(request, Permission.ADMINISTER)
        try:
            self._models.download(request.match_info["name"])
        except LocalModelError as exc:
            raise web.HTTPNotFound(text=str(exc)) from exc
        return web.json_response(self._state())

    async def _delete(self, request: web.Request) -> web.Response:
        """Deletes a downloaded local model."""
        WebAuth.caller(request, Permission.ADMINISTER)
        try:
            self._models.delete(request.match_info["name"])
        except LocalModelError as exc:
            raise web.HTTPConflict(text=str(exc)) from exc
        self._local.unload()
        return web.json_response(self._state())

    def _state(self) -> dict:
        return {
            "provider": self._settings.provider(),
            "available": self._embedder.is_available(),
            "model": self._embedder.model_id(),
            "local_model": self._settings.local_model(),
            "rerank": self._settings.rerank(),
            "rerank_model": self._settings.rerank_model(),
            "fields": [
                {
                    "variable": name,
                    "secret": name in K.SECRET,
                    "source": self._resolver.source_of(name),
                    "value": None if name in K.SECRET else self._resolver.value_of(name),
                }
                for name in K.names()
            ],
            "models": [state.model_dump() for state in self._models.states()],
        }

import time

from aiohttp import web

from aios.agents.catalog_error import CatalogError
from aios.entities.users.permission import Permission
from aios.imaging.image_generation_error import ImageGenerationError
from aios.imaging.image_provider import ImageProvider
from aios.imaging.image_quality import ImageQuality
from aios.imaging.image_request import ImageRequest
from aios.imaging.image_settings import ImageSettings as S
from aios.imaging.local_image_generator import LocalImageGenerator
from aios.imaging.local_image_model_error import LocalImageModelError
from aios.imaging.local_image_models import LocalImageModels
from aios.imaging.selected_image_generator import SelectedImageGenerator
from aios.variables.variable_catalog import VariableCatalog
from aios.variables.variable_resolver import VariableResolver
from aios.web.channel_settings_request import ChannelSettingsRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes

LABELS = {
    S.PROVIDER: "service",
    S.QUALITY: "quality",
    S.LOCAL_MODEL: "local model",
    S.OPENAI_KEY: "OpenAI key",
    S.OPENAI_MODEL: "OpenAI model",
    S.AZURE_ENDPOINT: "Azure OpenAI endpoint",
    S.AZURE_KEY: "Azure OpenAI key",
    S.AZURE_DEPLOYMENT: "Azure OpenAI deployment",
    S.GEMINI_KEY: "Gemini key",
    S.GEMINI_MODEL: "Gemini model",
}
MISSING = {
    ImageProvider.LOCAL: "the local model is not downloaded",
    ImageProvider.OPENAI: "no OpenAI key is set",
    ImageProvider.AZURE: "endpoint, key and deployment are not all set",
    ImageProvider.GEMINI: "no Gemini key is set",
}
CHECK_PROMPT = "A small red circle on a white background."


class ImageSettingsRoutes(WebRoutes):
    """Settings → Images: who draws the pictures agents make with `create_image`
    (a small model inside the container, OpenAI, Azure OpenAI or Google Gemini),
    its keys, model and default quality, as Variables (keys encrypted) with the
    environment as fallback, and the local models, downloaded into the data dir
    and deleted from here. The OpenAI and Azure keys are shared with Settings →
    Voice. Read for every picture, so a change needs no restart. Administrators
    only."""

    def __init__(
        self,
        variables: VariableCatalog,
        resolver: VariableResolver,
        settings: S,
        generator: SelectedImageGenerator,
        models: LocalImageModels,
        local: LocalImageGenerator,
    ) -> None:
        self._variables = variables
        self._resolver = resolver
        self._settings = settings
        self._generator = generator
        self._models = models
        self._local = local

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/settings/images", self._read)
        app.router.add_put("/api/settings/images", self._save)
        app.router.add_post("/api/settings/images/check", self._check)
        app.router.add_post("/api/settings/images/models/{name}", self._download)
        app.router.add_delete("/api/settings/images/models/{name}", self._delete)

    async def _read(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        return web.json_response(self._state())

    async def _save(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request, Permission.ADMINISTER)
        body = await RequestBody.parse(request, ChannelSettingsRequest)
        unknown = sorted(set(body.values) - set(LABELS))
        if unknown:
            raise web.HTTPBadRequest(text=f"images have no {', '.join(unknown)}")
        values = {name: value.strip() for name, value in body.values.items() if value.strip()}
        provider = values.get(S.PROVIDER)
        if provider is not None and provider not in set(ImageProvider):
            raise web.HTTPBadRequest(text=f"there is no image service {provider!r}")
        try:
            if S.LOCAL_MODEL in values:
                self._models.spec(values[S.LOCAL_MODEL])
        except LocalImageModelError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc
        quality = values.get(S.QUALITY)
        if quality is not None and quality not in set(ImageQuality):
            raise web.HTTPBadRequest(text=f"there is no image quality {quality!r}")
        for name, value in values.items():
            try:
                label = f"Images: {LABELS[name]}"
                secret = name in S.SECRET
                await self._variables.save(name, value, secret, False, label, caller.user.name)
            except CatalogError as exc:
                raise web.HTTPBadRequest(text=str(exc)) from exc
        return web.json_response(self._state())

    async def _check(self, request: web.Request) -> web.Response:
        """Draws one picture at low quality with what is saved (a few US cents at
        most from a service; locally the first one includes loading the model):
        proves the key, the model and the account's access, and how long a picture
        takes."""
        WebAuth.caller(request, Permission.ADMINISTER)
        provider = self._settings.provider()
        generator = self._generator.current()
        if not generator.is_available():
            missing = MISSING[provider]
            if provider is ImageProvider.LOCAL and not self._local.engine_installed():
                missing = "this ai-os image has no local image engine"
            return web.json_response({"ok": False, "detail": missing})
        started = time.monotonic()
        try:
            await generator.generate(ImageRequest(prompt=CHECK_PROMPT, quality=ImageQuality.LOW))
        except ImageGenerationError as exc:
            return web.json_response({"ok": False, "detail": str(exc)[:300]})
        except Exception as exc:  # noqa: BLE001 - whatever failed is what the admin needs to see
            return web.json_response({"ok": False, "detail": str(exc)[:300] or type(exc).__name__})
        seconds = time.monotonic() - started
        detail = f"works, drew a picture in {seconds:.1f} s"
        return web.json_response({"ok": True, "detail": detail})

    async def _download(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        try:
            self._models.download(request.match_info["name"])
        except LocalImageModelError as exc:
            raise web.HTTPNotFound(text=str(exc)) from exc
        return web.json_response(self._state())

    async def _delete(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        try:
            self._models.delete(request.match_info["name"])
        except LocalImageModelError as exc:
            raise web.HTTPConflict(text=str(exc)) from exc
        self._local.unload()
        return web.json_response(self._state())

    def _state(self) -> dict:
        return {
            "provider": self._settings.provider(),
            "local_model": self._settings.local_model(),
            "local_engine": self._local.engine_installed(),
            "quality": self._settings.quality(),
            "available": self._generator.is_available(),
            "fields": [
                {
                    "variable": name,
                    "secret": name in S.SECRET,
                    "source": self._resolver.source_of(name),
                    "value": None if name in S.SECRET else self._resolver.value_of(name),
                }
                for name in S.names()
            ],
            "models": [state.model_dump() for state in self._models.states()],
        }

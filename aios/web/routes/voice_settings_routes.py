import io
import time
import wave

from aiohttp import web

from aios.agents.catalog_error import CatalogError
from aios.entities.users.permission import Permission
from aios.transcription.local_model_error import LocalModelError
from aios.transcription.local_models import LocalModels
from aios.transcription.local_transcriber import LocalTranscriber
from aios.transcription.selected_transcriber import SelectedTranscriber
from aios.transcription.transcription_provider import TranscriptionProvider
from aios.transcription.transcription_settings import TranscriptionSettings as T
from aios.variables.variable_catalog import VariableCatalog
from aios.variables.variable_resolver import VariableResolver
from aios.web.channel_settings_request import ChannelSettingsRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes

LABELS = {
    T.PROVIDER: "service",
    T.LANGUAGE: "language",
    T.LOCAL_MODEL: "local model",
    T.OPENAI_KEY: "OpenAI key",
    T.OPENAI_MODEL: "OpenAI model",
    T.AZURE_ENDPOINT: "Azure OpenAI endpoint",
    T.AZURE_KEY: "Azure OpenAI key",
    T.AZURE_DEPLOYMENT: "Azure OpenAI deployment",
}
MISSING = {
    TranscriptionProvider.LOCAL: "the local model is not downloaded",
    TranscriptionProvider.OPENAI: "no OpenAI key is set",
    TranscriptionProvider.AZURE: "endpoint, key and deployment are not all set",
}


class VoiceSettingsRoutes(WebRoutes):
    """Settings → Voice: who turns speech into text (a model inside the container,
    OpenAI or Azure OpenAI), its keys and the language, as Variables (keys
    encrypted) with the environment as fallback; and the local models, downloaded
    into the data dir and deleted from here. Read for every recording, so a change
    needs no restart. Administrators only."""

    def __init__(
        self,
        variables: VariableCatalog,
        resolver: VariableResolver,
        settings: T,
        transcriber: SelectedTranscriber,
        models: LocalModels,
        local: LocalTranscriber,
    ) -> None:
        self._variables = variables
        self._resolver = resolver
        self._settings = settings
        self._transcriber = transcriber
        self._models = models
        self._local = local

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/settings/voice", self._read)
        app.router.add_put("/api/settings/voice", self._save)
        app.router.add_post("/api/settings/voice/check", self._check)
        app.router.add_post("/api/settings/voice/models/{name}", self._download)
        app.router.add_delete("/api/settings/voice/models/{name}", self._delete)

    async def _read(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        return web.json_response(self._state())

    async def _save(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request, Permission.ADMINISTER)
        body = await RequestBody.parse(request, ChannelSettingsRequest)
        unknown = sorted(set(body.values) - set(LABELS))
        if unknown:
            raise web.HTTPBadRequest(text=f"voice has no {', '.join(unknown)}")
        values = {name: value.strip() for name, value in body.values.items() if value.strip()}
        provider = values.get(T.PROVIDER)
        if provider is not None and provider not in set(TranscriptionProvider):
            raise web.HTTPBadRequest(text=f"there is no transcription service {provider!r}")
        try:
            if T.LOCAL_MODEL in values:
                self._models.spec(values[T.LOCAL_MODEL])
        except LocalModelError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc
        for name, value in values.items():
            try:
                await self._variables.save(
                    name, value, name in T.SECRET, False, f"Voice: {LABELS[name]}", caller.user.name
                )
            except CatalogError as exc:
                raise web.HTTPBadRequest(text=str(exc)) from exc
        return web.json_response(self._state())

    async def _check(self, request: web.Request) -> web.Response:
        """Writes out a second of silence with what is saved: proves the service
        answers, and how long it takes."""
        WebAuth.caller(request, Permission.ADMINISTER)
        provider = self._settings.provider()
        transcriber = self._transcriber.current()
        if not transcriber.is_available():
            return web.json_response({"ok": False, "detail": MISSING[provider]})
        started = time.monotonic()
        try:
            await transcriber.transcribe(self._silence(), "check.wav")
        except Exception as exc:  # noqa: BLE001 - whatever failed is what the admin needs to see
            return web.json_response({"ok": False, "detail": str(exc)[:300]})
        seconds = time.monotonic() - started
        return web.json_response({"ok": True, "detail": f"works, answered in {seconds:.1f} s"})

    async def _download(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        try:
            self._models.download(request.match_info["name"])
        except LocalModelError as exc:
            raise web.HTTPNotFound(text=str(exc)) from exc
        return web.json_response(self._state())

    async def _delete(self, request: web.Request) -> web.Response:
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
            "available": self._transcriber.is_available(),
            "local_model": self._settings.local_model(),
            "fields": [
                {
                    "variable": name,
                    "secret": name in T.SECRET,
                    "source": self._resolver.source_of(name),
                    "value": None if name in T.SECRET else self._resolver.value_of(name),
                }
                for name in T.names()
            ],
            "models": [state.model_dump() for state in self._models.states()],
        }

    @staticmethod
    def _silence() -> bytes:
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(16000)
            audio.writeframes(b"\0\0" * 16000)
        return buffer.getvalue()

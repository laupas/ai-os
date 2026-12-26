import time

from aiohttp import web

from aios.agents.catalog_error import CatalogError
from aios.entities.users.permission import Permission
from aios.synthesis.selected_synthesizer import SelectedSynthesizer
from aios.synthesis.speech_provider import SpeechProvider
from aios.synthesis.speech_settings import SpeechSettings as S
from aios.synthesis.speech_voices import SpeechVoices
from aios.variables.variable_catalog import VariableCatalog
from aios.variables.variable_resolver import VariableResolver
from aios.web.channel_settings_request import ChannelSettingsRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes

LABELS = {
    S.PROVIDER: "service",
    S.VOICE: "voice",
    S.OPENAI_MODEL: "OpenAI model",
    S.AZURE_DEPLOYMENT: "Azure OpenAI TTS deployment",
    S.OPENAI_KEY: "OpenAI key",
    S.AZURE_ENDPOINT: "Azure OpenAI endpoint",
    S.AZURE_KEY: "Azure OpenAI key",
}
# What a greeting sounds like, per voice provider, said when the admin tests it.
SAMPLE = "Hello, this is how ai-os will sound."
MISSING = {
    SpeechProvider.OPENAI: "no OpenAI key is set",
    SpeechProvider.AZURE: "endpoint, key and deployment are not all set",
    SpeechProvider.OFF: "speech is off (the local model has no voice)",
}


class SpeechSettingsRoutes(WebRoutes):
    """Settings → Speech output: who reads ai-os's replies aloud on the voice page
    (OpenAI, Azure OpenAI, or the same service as transcription), the voice and the
    account keys, as Variables (keys encrypted) with the environment as fallback.
    Read for every reply spoken, so a change needs no restart. Administrators only."""

    def __init__(
        self,
        variables: VariableCatalog,
        resolver: VariableResolver,
        settings: S,
        synthesizer: SelectedSynthesizer,
    ) -> None:
        self._variables = variables
        self._resolver = resolver
        self._settings = settings
        self._synthesizer = synthesizer

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/settings/speech", self._read)
        app.router.add_put("/api/settings/speech", self._save)
        app.router.add_post("/api/settings/speech/check", self._check)
        app.router.add_post("/api/settings/speech/sample", self._sample)

    async def _read(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        return web.json_response(self._state())

    async def _save(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request, Permission.ADMINISTER)
        body = await RequestBody.parse(request, ChannelSettingsRequest)
        unknown = sorted(set(body.values) - set(LABELS))
        if unknown:
            raise web.HTTPBadRequest(text=f"speech output has no {', '.join(unknown)}")
        values = {name: value.strip() for name, value in body.values.items() if value.strip()}
        provider = values.get(S.PROVIDER)
        if provider is not None and provider not in set(SpeechProvider):
            raise web.HTTPBadRequest(text=f"there is no speech service {provider!r}")
        voice = values.get(S.VOICE)
        if voice is not None and voice.lower() not in SpeechVoices.ALL:
            raise web.HTTPBadRequest(text=f"there is no voice {voice!r}")
        for name, value in values.items():
            try:
                description = f"Speech: {LABELS[name]}"
                await self._variables.save(
                    name, value, name in S.SECRET, False, description, caller.user.name
                )
            except CatalogError as exc:
                raise web.HTTPBadRequest(text=str(exc)) from exc
        return web.json_response(self._state())

    async def _check(self, request: web.Request) -> web.Response:
        """Speaks a short greeting with what is saved: proves the service answers,
        and how long it takes."""
        WebAuth.caller(request, Permission.ADMINISTER)
        if not self._synthesizer.is_available():
            return web.json_response({"ok": False, "detail": MISSING[self._settings.provider()]})
        started = time.monotonic()
        try:
            audio = await self._synthesizer.synthesize(SAMPLE, self._settings.voice())
        except Exception as exc:  # noqa: BLE001 - whatever failed is what the admin needs to see
            return web.json_response({"ok": False, "detail": str(exc)[:300]})
        seconds = time.monotonic() - started
        return web.json_response(
            {"ok": True, "detail": f"works, {len(audio) // 1024} KB in {seconds:.1f} s"}
        )

    async def _sample(self, request: web.Request) -> web.Response:
        """A short greeting spoken with the chosen voice (`?voice=`, the saved one
        otherwise), as MP3, so an administrator can hear how a voice sounds before
        saving it. Uses the saved service and keys."""
        WebAuth.caller(request, Permission.ADMINISTER)
        if not self._synthesizer.is_available():
            raise web.HTTPServiceUnavailable(text=MISSING[self._settings.provider()])
        voice = SpeechVoices.clean(request.query.get("voice") or self._settings.voice())
        try:
            audio = await self._synthesizer.synthesize(SAMPLE, voice)
        except Exception as exc:  # noqa: BLE001 - whatever failed is what the admin needs to hear about
            raise web.HTTPBadGateway(text=str(exc)[:300]) from exc
        return web.Response(body=audio, content_type="audio/mpeg")

    def _state(self) -> dict:
        return {
            "provider": self._settings.provider(),
            "available": self._synthesizer.is_available(),
            "voice": self._settings.voice(),
            "voices": list(SpeechVoices.ALL),
            "fields": [
                {
                    "variable": name,
                    "secret": name in S.SECRET,
                    "source": self._resolver.source_of(name),
                    "value": None if name in S.SECRET else self._resolver.value_of(name),
                }
                for name in S.names()
            ],
        }

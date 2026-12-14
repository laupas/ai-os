from aiohttp import web

from aios.entities.users.permission import Permission
from aios.web.audio_transcription import AudioTranscription
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes


class VoiceRoutes(WebRoutes):
    """Speech into text for talking with ai-os instead of typing.

    The browser records what was said and posts it as the raw request body; the
    transcript comes back. The voice page sends it as a chat message marked as
    voice and speaks the reply; the chat's microphone puts it into the message box
    to be checked first. Transcribing costs, so it takes the `voice` permission.
    """

    def __init__(self, transcription: AudioTranscription) -> None:
        self._transcription = transcription

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/voice", self._status)
        app.router.add_post("/api/voice/transcriptions", self._transcribe)

    async def _status(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.VOICE)
        return web.json_response({"available": self._transcription.available()})

    async def _transcribe(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request, Permission.VOICE)
        # Their own language only; otherwise Settings → Voice decides.
        return await self._transcription.respond(request, caller.user.language)

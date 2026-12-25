from aiohttp import web

from aios.entities.users.permission import Permission
from aios.synthesis.speech_settings import SpeechSettings
from aios.synthesis.speech_voices import SpeechVoices
from aios.web.audio_transcription import AudioTranscription
from aios.web.speech_synthesis import SpeechSynthesis
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes


class VoiceRoutes(WebRoutes):
    """Talking with ai-os instead of typing: speech into text, and the reply back
    into speech.

    The browser records what was said and posts it as the raw request body; the
    transcript comes back. The voice page sends it as a chat message marked as voice
    and, when a server voice is set up, posts the reply's text to `/speech` and plays
    the audio that comes back (otherwise it falls back to the browser's own voices).
    Both cost, so both take the `voice` permission.
    """

    def __init__(
        self,
        transcription: AudioTranscription,
        speech: SpeechSynthesis,
        speech_settings: SpeechSettings,
    ) -> None:
        self._transcription = transcription
        self._speech = speech
        self._speech_settings = speech_settings

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/voice", self._status)
        app.router.add_post("/api/voice/transcriptions", self._transcribe)
        app.router.add_post("/api/voice/speech", self._speak)

    async def _status(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.VOICE)
        return web.json_response(
            {
                "available": self._transcription.available(),
                "speech": self._speech.available(),
                "voices": list(SpeechVoices.ALL),
                "voice": self._speech_settings.voice(),
            }
        )

    async def _transcribe(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request, Permission.VOICE)
        # Their own language only; otherwise Settings → Voice decides.
        return await self._transcription.respond(request, caller.user.language)

    async def _speak(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.VOICE)
        return await self._speech.respond(request)

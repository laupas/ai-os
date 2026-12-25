import logging

from aiohttp import web

from aios.synthesis.speech_voices import SpeechVoices
from aios.synthesis.synthesizer import Synthesizer
from aios.web.request_body import RequestBody
from aios.web.speech_request import SpeechRequest

log = logging.getLogger(__name__)

# The speech services cap their input near 4096 characters; the voice page sends a
# sentence at a time, so this only ever bites a whole message read from chat.
MAX_TEXT = 4000


class SpeechSynthesis:
    """A piece of text posted as JSON, answered with the spoken audio (MP3). Who may
    ask is the route's to decide (the `voice` permission)."""

    def __init__(self, synthesizer: Synthesizer) -> None:
        self._synthesizer = synthesizer

    def available(self) -> bool:
        return self._synthesizer.is_available()

    async def respond(self, request: web.Request) -> web.Response:
        if not self._synthesizer.is_available():
            raise web.HTTPServiceUnavailable(text="speech is not set up (Settings → Speech output)")
        body = await RequestBody.parse(request, SpeechRequest)
        text = body.text.strip()
        if not text:
            raise web.HTTPBadRequest(text="no text")
        if len(text) > MAX_TEXT:
            raise web.HTTPRequestEntityTooLarge(max_size=MAX_TEXT, actual_size=len(text))
        try:
            audio = await self._synthesizer.synthesize(text, SpeechVoices.clean(body.voice))
        except Exception as exc:
            log.warning("speech failed: %s", exc)
            raise web.HTTPBadGateway(text="speech failed") from exc
        return web.Response(body=audio, content_type="audio/mpeg")

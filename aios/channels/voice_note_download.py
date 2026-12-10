import aiohttp

MAX_VOICE_NOTE_BYTES = 25 * 1024**2
"""The most of a voice note read from a channel: about what transcription services
take, and far more than minutes of speech."""


class VoiceNoteDownload:
    """Reads a voice note a channel sent, up to `max_bytes`, so a large file never
    fills memory. `headers` go only with this one request."""

    def __init__(self, max_bytes: int = MAX_VOICE_NOTE_BYTES) -> None:
        self._max_bytes = max_bytes

    async def fetch(self, url: str, headers: dict[str, str] | None = None) -> bytes:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers or {}) as response:
                response.raise_for_status()
                if (response.content_length or 0) > self._max_bytes:
                    raise ValueError("the voice note is larger than the limit")
                data = bytearray()
                async for chunk in response.content.iter_chunked(64 * 1024):
                    data += chunk
                    if len(data) > self._max_bytes:
                        raise ValueError("the voice note is larger than the limit")
        return bytes(data)

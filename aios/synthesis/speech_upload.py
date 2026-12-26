import aiohttp


class SpeechUpload:
    """One request to an OpenAI-style speech endpoint (OpenAI's own, or Azure
    OpenAI's), answered with the spoken audio as MP3 bytes."""

    TIMEOUT = aiohttp.ClientTimeout(total=120)
    FORMAT = "mp3"

    @classmethod
    async def send(
        cls, url: str, headers: dict[str, str], model: str, voice: str, text: str
    ) -> bytes:
        payload = {
            "model": model,
            "voice": voice,
            "input": text,
            "response_format": cls.FORMAT,
        }
        async with aiohttp.ClientSession(headers=headers, timeout=cls.TIMEOUT) as session:
            async with session.post(url, json=payload) as response:
                body = await response.read()
                if response.status >= 300:
                    detail = body[:300].decode("utf-8", "replace")
                    raise RuntimeError(f"speech failed ({response.status}): {detail}")
                return body

import aiohttp


class TranscriptionUpload:
    """One recording posted to an OpenAI-style transcription endpoint (OpenAI's own,
    or Azure OpenAI's), answered with its text."""

    TIMEOUT = aiohttp.ClientTimeout(total=120)

    @classmethod
    async def send(
        cls,
        url: str,
        headers: dict[str, str],
        model: str,
        language: str | None,
        audio: bytes,
        filename: str,
    ) -> str:
        form = aiohttp.FormData()
        form.add_field("model", model)
        if language:
            form.add_field("language", language)
        form.add_field("file", audio, filename=filename)
        async with aiohttp.ClientSession(headers=headers, timeout=cls.TIMEOUT) as session:
            async with session.post(url, data=form) as response:
                body = await response.json(content_type=None)
                if response.status >= 300:
                    raise RuntimeError(f"transcription failed ({response.status}): {body}")
                return str(body.get("text", "")).strip()

import base64
import json
from typing import Any

import aiohttp

from aios.imaging.generated_image import GeneratedImage
from aios.imaging.image_generation_error import ImageGenerationError
from aios.imaging.image_request import ImageRequest

EXTENSIONS = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}


class ImageApi:
    """An OpenAI-style image endpoint (OpenAI's own, or Azure OpenAI's v1 API):
    `<base>/images/generations` draws, `<base>/images/edits` changes a picture.
    Answered with one PNG, from the GPT image models (gpt-image-2.6-flare and the
    like)."""

    TIMEOUT = aiohttp.ClientTimeout(total=300)

    @classmethod
    async def generate(
        cls, base_url: str, headers: dict[str, str], model: str, request: ImageRequest
    ) -> GeneratedImage:
        fields = {
            "model": model,
            "prompt": request.prompt,
            "size": request.shape.size,
            "quality": request.quality.value,
            "n": 1,
            "output_format": "png",
        }
        async with aiohttp.ClientSession(headers=headers, timeout=cls.TIMEOUT) as session:
            if request.source is None:
                url = f"{base_url}/images/generations"
                async with session.post(url, json=fields) as response:
                    return await cls._image(response)
            form = aiohttp.FormData()
            for name, value in fields.items():
                form.add_field(name, str(value))
            kind = request.source_type or "image/png"
            form.add_field(
                "image",
                request.source,
                filename=f"source.{EXTENSIONS.get(kind, 'png')}",
                content_type=kind,
            )
            async with session.post(f"{base_url}/images/edits", data=form) as response:
                return await cls._image(response)

    @staticmethod
    async def _image(response: aiohttp.ClientResponse) -> GeneratedImage:
        text = await response.text()
        try:
            body: Any = json.loads(text)
        except ValueError:
            body = None
        if response.status >= 300 or not isinstance(body, dict):
            detail = text[:300]
            if isinstance(body, dict) and isinstance(body.get("error"), dict):
                detail = str(body["error"].get("message") or detail)
            raise ImageGenerationError(f"the image service said {response.status}: {detail}")
        try:
            return GeneratedImage(data=base64.b64decode(body["data"][0]["b64_json"]))
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ImageGenerationError("the image service sent no picture") from exc

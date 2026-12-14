import base64
import json
from typing import Any

import aiohttp

from aios.imaging.generated_image import GeneratedImage
from aios.imaging.image_generation_error import ImageGenerationError
from aios.imaging.image_generator import ImageGenerator
from aios.imaging.image_quality import ImageQuality
from aios.imaging.image_request import ImageRequest
from aios.imaging.image_settings import ImageSettings

URL = "https://generativelanguage.googleapis.com/v1beta"
API_REVISION = "2026-05-20"


class GeminiImageGenerator(ImageGenerator):
    """Google's Gemini image models (Nano Banana: gemini-nano-banana-3 and the
    like) through the Gemini API's Interactions endpoint, with a key from Google AI
    Studio. A picture to change goes along as an input part. The pictures carry
    Google's SynthID watermark in their pixels. Off without a key."""

    TIMEOUT = aiohttp.ClientTimeout(total=300)

    def __init__(self, settings: ImageSettings, base_url: str = URL) -> None:
        self._settings = settings
        self._base_url = base_url

    def is_available(self) -> bool:
        return bool(self._settings.gemini_key())

    async def generate(self, request: ImageRequest) -> GeneratedImage:
        parts: list[dict[str, Any]] = [{"type": "text", "text": request.prompt}]
        if request.source is not None:
            parts.append(
                {
                    "type": "image",
                    "mime_type": request.source_type or "image/png",
                    "data": base64.b64encode(request.source).decode(),
                }
            )
        body = {
            "model": self._settings.gemini_model(),
            "input": parts,
            "response_format": {
                "type": "image",
                "mime_type": "image/png",
                "aspect_ratio": request.shape.aspect_ratio,
                "image_size": "2K" if request.quality is ImageQuality.HIGH else "1K",
            },
        }
        headers = {
            "x-goog-api-key": self._settings.gemini_key() or "",
            "Api-Revision": API_REVISION,
        }
        async with aiohttp.ClientSession(headers=headers, timeout=self.TIMEOUT) as session:
            async with session.post(f"{self._base_url}/interactions", json=body) as response:
                text = await response.text()
                status = response.status
        try:
            answer: Any = json.loads(text)
        except ValueError:
            answer = None
        if status >= 300 or not isinstance(answer, dict):
            detail = text[:300]
            if isinstance(answer, dict) and isinstance(answer.get("error"), dict):
                detail = str(answer["error"].get("message") or detail)
            raise ImageGenerationError(f"the image service said {status}: {detail}")
        data = self._image_of(answer)
        if data is None:
            said = self._text_of(answer)
            raise ImageGenerationError(
                "the image service sent no picture" + (f": {said[:300]}" if said else "")
            )
        try:
            return GeneratedImage(data=base64.b64decode(data))
        except ValueError as exc:
            raise ImageGenerationError("the image service sent no picture") from exc

    @staticmethod
    def _image_of(answer: dict) -> str | None:
        """The picture's base64 from the Interactions answer (`steps`), or from the
        older generateContent shape (`candidates`) should a revision send that."""
        for step in answer.get("steps") or []:
            if isinstance(step, dict) and step.get("type") == "model_output":
                for block in step.get("content") or []:
                    if isinstance(block, dict) and block.get("type") == "image":
                        if block.get("data"):
                            return str(block["data"])
        for candidate in answer.get("candidates") or []:
            for part in ((candidate or {}).get("content") or {}).get("parts") or []:
                inline = (part or {}).get("inlineData") or (part or {}).get("inline_data")
                if isinstance(inline, dict) and inline.get("data"):
                    return str(inline["data"])
        return None

    @staticmethod
    def _text_of(answer: dict) -> str:
        """What the model wrote instead, e.g. why it would not draw."""
        texts = [
            str(block.get("text"))
            for step in answer.get("steps") or []
            if isinstance(step, dict)
            for block in step.get("content") or []
            if isinstance(block, dict) and block.get("type") == "text" and block.get("text")
        ]
        return " ".join(texts).strip()

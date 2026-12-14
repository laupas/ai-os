import base64

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from aios.imaging.gemini_image_generator import GeminiImageGenerator
from aios.imaging.image_generation_error import ImageGenerationError
from aios.imaging.image_quality import ImageQuality
from aios.imaging.image_request import ImageRequest
from aios.imaging.image_settings import ImageSettings
from aios.imaging.image_shape import ImageShape
from tests.fakes.fake_image_generator import tiny_png

PNG64 = base64.b64encode(tiny_png()).decode()


class Resolver:
    def __init__(self, values: dict[str, str]) -> None:
        self._values = values

    def value_of(self, name: str) -> str | None:
        return self._values.get(name)


class FakeGemini:
    """The Gemini API's Interactions endpoint, answering with `answer`."""

    def __init__(self, answer: dict, status: int = 200) -> None:
        self.answer = answer
        self.status = status
        self.seen: list[tuple[dict, dict[str, str]]] = []

    def app(self) -> web.Application:
        app = web.Application()
        app.router.add_post("/v1beta/interactions", self._interactions)
        return app

    async def _interactions(self, request: web.Request) -> web.Response:
        self.seen.append((await request.json(), dict(request.headers)))
        return web.json_response(self.answer, status=self.status)


async def _draw(fake: FakeGemini, request: ImageRequest) -> bytes:
    server = TestServer(fake.app())
    await server.start_server()
    settings = ImageSettings(Resolver({"GEMINI_API_KEY": "g-key"}))  # type: ignore[arg-type]
    try:
        generator = GeminiImageGenerator(settings, base_url=str(server.make_url("/v1beta")))
        assert generator.is_available()
        return (await generator.generate(request)).data
    finally:
        await server.close()


def _steps(*content: dict) -> dict:
    return {"steps": [{"type": "model_output", "content": list(content)}]}


async def test_drawing_sends_prompt_shape_and_size_and_reads_the_steps() -> None:
    fake = FakeGemini(_steps({"type": "text", "text": "Here"}, {"type": "image", "data": PNG64}))
    data = await _draw(
        fake, ImageRequest(prompt="fox", shape=ImageShape.LANDSCAPE, quality=ImageQuality.HIGH)
    )
    assert data == tiny_png()
    [(body, headers)] = fake.seen
    assert headers["x-goog-api-key"] == "g-key"
    assert body == {
        "model": "gemini-nano-banana-3",
        "input": [{"type": "text", "text": "fox"}],
        "response_format": {
            "type": "image",
            "mime_type": "image/png",
            "aspect_ratio": "3:2",
            "image_size": "2K",
        },
    }


async def test_a_picture_to_change_goes_along_inline() -> None:
    fake = FakeGemini(_steps({"type": "image", "data": PNG64}))
    await _draw(fake, ImageRequest(prompt="red", source=b"jpeg", source_type="image/jpeg"))
    [(body, _)] = fake.seen
    assert body["input"][1] == {
        "type": "image",
        "mime_type": "image/jpeg",
        "data": base64.b64encode(b"jpeg").decode(),
    }
    assert body["response_format"]["image_size"] == "1K"


async def test_the_older_candidates_shape_is_read_too() -> None:
    fake = FakeGemini({"candidates": [{"content": {"parts": [{"inlineData": {"data": PNG64}}]}}]})
    assert await _draw(fake, ImageRequest(prompt="x")) == tiny_png()


async def test_a_refusal_in_words_or_an_error_says_why() -> None:
    fake = FakeGemini(_steps({"type": "text", "text": "I cannot draw that."}))
    with pytest.raises(ImageGenerationError, match="no picture: I cannot draw that"):
        await _draw(fake, ImageRequest(prompt="x"))
    fake = FakeGemini({"error": {"message": "API key not valid"}}, status=400)
    with pytest.raises(ImageGenerationError, match="400: API key not valid"):
        await _draw(fake, ImageRequest(prompt="x"))

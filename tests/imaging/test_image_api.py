import base64

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from aios.imaging.image_generation_error import ImageGenerationError
from aios.imaging.image_quality import ImageQuality
from aios.imaging.image_request import ImageRequest
from aios.imaging.image_settings import ImageSettings
from aios.imaging.image_shape import ImageShape
from aios.imaging.openai_image_generator import OpenAiImageGenerator
from tests.fakes.fake_image_generator import tiny_png


class Resolver:
    def __init__(self, values: dict[str, str]) -> None:
        self._values = values

    def value_of(self, name: str) -> str | None:
        return self._values.get(name)


class FakeOpenAi:
    """OpenAI's two image endpoints, as far as ai-os uses them."""

    def __init__(self, status: int = 200) -> None:
        self.status = status
        self.seen: list[tuple[str, dict, str]] = []

    def app(self) -> web.Application:
        app = web.Application()
        app.router.add_post("/v1/images/generations", self._generations)
        app.router.add_post("/v1/images/edits", self._edits)
        return app

    async def _generations(self, request: web.Request) -> web.Response:
        self.seen.append(("generations", await request.json(), request.headers["Authorization"]))
        return self._answer()

    async def _edits(self, request: web.Request) -> web.Response:
        form = await request.post()
        fields = {k: (v if isinstance(v, str) else v.content_type) for k, v in form.items()}
        self.seen.append(("edits", fields, request.headers["Authorization"]))
        return self._answer()

    def _answer(self) -> web.Response:
        if self.status != 200:
            return web.json_response(
                {"error": {"message": "Your request was rejected"}}, status=self.status
            )
        return web.json_response({"data": [{"b64_json": base64.b64encode(tiny_png()).decode()}]})


async def _generator(fake: FakeOpenAi) -> tuple[OpenAiImageGenerator, TestServer]:
    server = TestServer(fake.app())
    await server.start_server()
    settings = ImageSettings(Resolver({"OPENAI_API_KEY": "sk-x"}))  # type: ignore[arg-type]
    return OpenAiImageGenerator(settings, base_url=str(server.make_url("/v1"))), server


async def test_drawing_posts_the_request_and_returns_the_png() -> None:
    fake = FakeOpenAi()
    generator, server = await _generator(fake)
    try:
        image = await generator.generate(
            ImageRequest(prompt="fox", shape=ImageShape.PORTRAIT, quality=ImageQuality.LOW)
        )
    finally:
        await server.close()
    assert image.data == tiny_png()
    [(endpoint, body, auth)] = fake.seen
    assert endpoint == "generations" and auth == "Bearer sk-x"
    assert body == {
        "model": "gpt-image-2.6-flare",
        "prompt": "fox",
        "size": "1024x1536",
        "quality": "low",
        "n": 1,
        "output_format": "png",
    }


async def test_changing_a_picture_uploads_it_to_edits() -> None:
    fake = FakeOpenAi()
    generator, server = await _generator(fake)
    try:
        await generator.generate(
            ImageRequest(prompt="red", source=tiny_png(), source_type="image/png")
        )
    finally:
        await server.close()
    [(endpoint, fields, _)] = fake.seen
    assert endpoint == "edits" and fields["prompt"] == "red" and fields["image"] == "image/png"


async def test_a_refusal_carries_the_services_message() -> None:
    generator, server = await _generator(FakeOpenAi(status=400))
    try:
        with pytest.raises(ImageGenerationError, match="400: Your request was rejected"):
            await generator.generate(ImageRequest(prompt="x"))
    finally:
        await server.close()

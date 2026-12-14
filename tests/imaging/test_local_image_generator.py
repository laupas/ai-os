import asyncio
from pathlib import Path

import pytest

from aios.imaging.image_generation_error import ImageGenerationError
from aios.imaging.image_quality import ImageQuality
from aios.imaging.image_request import ImageRequest
from aios.imaging.image_settings import ImageSettings
from aios.imaging.local_image_generator import LocalImageGenerator
from aios.imaging.local_image_models import LocalImageModels
from tests.fakes.fake_diffusion_engine import FakeDiffusionEngine, fake_image_fetch
from tests.fakes.fake_image_generator import tiny_png


class Resolver:
    def __init__(self, values: dict[str, str]) -> None:
        self.values = values

    def value_of(self, name: str) -> str | None:
        return self.values.get(name)


async def _setup(
    tmp_path: Path, idle_seconds: float = 600
) -> tuple[LocalImageGenerator, LocalImageModels, FakeDiffusionEngine, Resolver]:
    resolver = Resolver({})
    models = LocalImageModels(tmp_path, fake_image_fetch)
    engine = FakeDiffusionEngine()
    settings = ImageSettings(resolver)  # type: ignore[arg-type]
    return LocalImageGenerator(settings, models, engine, idle_seconds), models, engine, resolver


async def test_off_until_downloaded_then_draws_and_keeps_the_model_loaded(tmp_path) -> None:
    generator, models, engine, _ = await _setup(tmp_path)
    assert not generator.is_available()
    with pytest.raises(ImageGenerationError, match="not downloaded"):
        await generator.generate(ImageRequest(prompt="x"))
    models.download("sd-turbo")
    await models.wait("sd-turbo")
    assert generator.is_available()
    image = await generator.generate(ImageRequest(prompt="fox", quality=ImageQuality.LOW))
    await generator.generate(ImageRequest(prompt="cat"))
    assert image.data == tiny_png()
    assert engine.loads == ["sd-turbo"]
    assert [r.prompt for _, r in engine.drawn] == ["fox", "cat"]


async def test_another_model_replaces_the_loaded_one(tmp_path) -> None:
    generator, models, engine, resolver = await _setup(tmp_path)
    for name in ("sd-turbo", "sdxl-turbo"):
        models.download(name)
        await models.wait(name)
    await generator.generate(ImageRequest(prompt="x"))
    resolver.values["AIOS_IMAGE_LOCAL_MODEL"] = "sdxl-turbo"
    await generator.generate(ImageRequest(prompt="x"))
    assert engine.loads == ["sd-turbo", "sdxl-turbo"]


async def test_the_model_is_let_go_when_idle(tmp_path) -> None:
    generator, models, engine, _ = await _setup(tmp_path, idle_seconds=0.01)
    models.download("sd-turbo")
    await models.wait("sd-turbo")
    await generator.generate(ImageRequest(prompt="x"))
    await asyncio.sleep(0.05)
    await generator.generate(ImageRequest(prompt="y"))
    assert engine.loads == ["sd-turbo", "sd-turbo"]


async def test_without_the_engine_it_is_off(tmp_path) -> None:
    generator, models, engine, _ = await _setup(tmp_path)
    models.download("sd-turbo")
    await models.wait("sd-turbo")
    engine.installed = False
    assert not generator.is_available()
    with pytest.raises(ImageGenerationError, match="no local image engine"):
        await generator.generate(ImageRequest(prompt="x"))


async def test_a_failed_download_is_shown_and_nothing_stays(tmp_path) -> None:
    def broken(repo: str, path: str, target: Path) -> None:
        raise OSError("hub unreachable")

    models = LocalImageModels(tmp_path, broken)
    models.download("sd-turbo")
    await models.wait("sd-turbo")
    state = models.state("sd-turbo")
    assert state.state == "failed" and state.error == "hub unreachable"
    assert not (tmp_path / "sd-turbo").exists()

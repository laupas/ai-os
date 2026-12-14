import asyncio
import logging
from typing import Any

from aios.imaging.diffusion_engine import DiffusionEngine
from aios.imaging.generated_image import GeneratedImage
from aios.imaging.image_generation_error import ImageGenerationError
from aios.imaging.image_generator import ImageGenerator
from aios.imaging.image_request import ImageRequest
from aios.imaging.image_settings import ImageSettings
from aios.imaging.local_image_models import LocalImageModels

log = logging.getLogger(__name__)


class LocalImageGenerator(ImageGenerator):
    """Draws inside the container with the model chosen in Settings → Images
    (stable-diffusion.cpp on the CPU). Off until that model is downloaded and the
    engine is in the image.

    One picture at a time: each holds the CPU for half a minute or more. The model
    stays loaded after the first picture, since loading takes as long as drawing,
    and is let go after `idle_seconds` without one, since it holds gigabytes."""

    def __init__(
        self,
        settings: ImageSettings,
        models: LocalImageModels,
        engine: DiffusionEngine | None = None,
        idle_seconds: float = 600,
    ) -> None:
        self._settings = settings
        self._models = models
        self._engine = engine or DiffusionEngine()
        self._idle_seconds = idle_seconds
        self._lock = asyncio.Lock()
        self._loaded: tuple[str, Any] | None = None
        self._release: asyncio.TimerHandle | None = None

    def engine_installed(self) -> bool:
        return self._engine.is_installed()

    def is_available(self) -> bool:
        return self._engine.is_installed() and self._models.is_ready(self._settings.local_model())

    async def generate(self, request: ImageRequest) -> GeneratedImage:
        name = self._settings.local_model()
        if not self._engine.is_installed():
            raise ImageGenerationError("this ai-os image has no local image engine")
        if not self._models.is_ready(name):
            raise ImageGenerationError(f"the local image model {name} is not downloaded")
        spec = self._models.spec(name)
        async with self._lock:
            if self._release is not None:
                self._release.cancel()
            try:
                model = await self._model(name)
                png = await asyncio.to_thread(self._engine.draw, model, spec, request)
            except ImageGenerationError:
                raise
            except Exception as exc:  # noqa: BLE001 - the engine's own failures
                log.exception("local image model %s failed", name)
                raise ImageGenerationError(f"the local model failed: {exc}") from exc
            finally:
                self._release = asyncio.get_running_loop().call_later(
                    self._idle_seconds, self.unload
                )
        return GeneratedImage(data=png)

    def unload(self) -> None:
        if self._loaded is not None:
            log.info("local image model %s unloaded", self._loaded[0])
        self._loaded = None

    async def _model(self, name: str) -> Any:
        if self._loaded is None or self._loaded[0] != name:
            self._loaded = None  # the old one goes before the new one takes memory
            spec, path = self._models.spec(name), self._models.path_of(name)
            log.info("loading local image model %s", name)
            self._loaded = (name, await asyncio.to_thread(self._engine.load, spec, path))
        return self._loaded[1]

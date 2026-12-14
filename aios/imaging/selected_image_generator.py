from aios.imaging.generated_image import GeneratedImage
from aios.imaging.image_generator import ImageGenerator
from aios.imaging.image_request import ImageRequest
from aios.imaging.image_settings import ImageSettings


class SelectedImageGenerator(ImageGenerator):
    """The image service Settings → Images chose, asked anew for every picture."""

    def __init__(self, settings: ImageSettings, by_provider: dict[str, ImageGenerator]) -> None:
        self._settings = settings
        self._by_provider = by_provider

    def current(self) -> ImageGenerator:
        return self._by_provider[self._settings.provider()]

    def is_available(self) -> bool:
        return self.current().is_available()

    async def generate(self, request: ImageRequest) -> GeneratedImage:
        return await self.current().generate(request)

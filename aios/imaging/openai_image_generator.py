from aios.imaging.generated_image import GeneratedImage
from aios.imaging.image_api import ImageApi
from aios.imaging.image_generator import ImageGenerator
from aios.imaging.image_request import ImageRequest
from aios.imaging.image_settings import ImageSettings

URL = "https://api.openai.com/v1"


class OpenAiImageGenerator(ImageGenerator):
    """OpenAI's image API (GPT image models: gpt-image-2.6-flare, the default, or
    gpt-image-2.6-sunburst for more detail). Off without a key."""

    def __init__(self, settings: ImageSettings, base_url: str = URL) -> None:
        self._settings = settings
        self._base_url = base_url

    def is_available(self) -> bool:
        return bool(self._settings.openai_key())

    async def generate(self, request: ImageRequest) -> GeneratedImage:
        headers = {"Authorization": f"Bearer {self._settings.openai_key()}"}
        return await ImageApi.generate(
            self._base_url, headers, self._settings.openai_model(), request
        )

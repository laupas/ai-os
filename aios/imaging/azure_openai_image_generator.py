from aios.imaging.generated_image import GeneratedImage
from aios.imaging.image_api import ImageApi
from aios.imaging.image_generator import ImageGenerator
from aios.imaging.image_request import ImageRequest
from aios.imaging.image_settings import ImageSettings


class AzureOpenAiImageGenerator(ImageGenerator):
    """An image model deployed in Azure OpenAI (gpt-image-1 and later), through its
    v1 API: the deployment's name goes where OpenAI has the model. Off until
    endpoint, key and deployment are set."""

    def __init__(self, settings: ImageSettings) -> None:
        self._settings = settings

    def is_available(self) -> bool:
        s = self._settings
        return bool(s.azure_endpoint() and s.azure_key() and s.azure_deployment())

    async def generate(self, request: ImageRequest) -> GeneratedImage:
        s = self._settings
        return await ImageApi.generate(
            f"{s.azure_endpoint()}/openai/v1",
            {"api-key": s.azure_key() or ""},
            s.azure_deployment() or "",
            request,
        )

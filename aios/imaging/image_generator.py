from abc import ABC, abstractmethod

from aios.imaging.generated_image import GeneratedImage
from aios.imaging.image_request import ImageRequest


class ImageGenerator(ABC):
    """Draws pictures for agents."""

    @abstractmethod
    def is_available(self) -> bool:
        """Whether it is set up well enough to be asked."""

    @abstractmethod
    async def generate(self, request: ImageRequest) -> GeneratedImage:
        """Raises `ImageGenerationError`."""

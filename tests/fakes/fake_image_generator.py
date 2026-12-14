import io

from PIL import Image

from aios.imaging.generated_image import GeneratedImage
from aios.imaging.image_generation_error import ImageGenerationError
from aios.imaging.image_generator import ImageGenerator
from aios.imaging.image_request import ImageRequest


def tiny_png(color: str = "red") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (4, 4), color).save(out, "PNG")
    return out.getvalue()


class FakeImageGenerator(ImageGenerator):
    """Draws a tiny PNG and keeps what it was asked; `available` and `error`
    steer it."""

    def __init__(self, available: bool = True, error: str | None = None) -> None:
        self.available = available
        self.error = error
        self.requests: list[ImageRequest] = []

    def is_available(self) -> bool:
        return self.available

    async def generate(self, request: ImageRequest) -> GeneratedImage:
        self.requests.append(request)
        if self.error:
            raise ImageGenerationError(self.error)
        return GeneratedImage(data=tiny_png())

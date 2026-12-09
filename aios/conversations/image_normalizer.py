import io
import warnings

from PIL import Image, ImageOps, UnidentifiedImageError

from aios.conversations.invalid_image_error import InvalidImageError
from aios.conversations.normalized_image import NormalizedImage

FORMATS = ("JPEG", "PNG", "GIF", "WEBP", "BMP", "TIFF")


class ImageNormalizer:
    """Turns whatever a channel received into an image the Claude API takes.

    The bytes are decoded, so anything that is not really an image is refused, and
    re-encoded: turned upright by its EXIF orientation, scaled so its long side is
    at most `max_side` (larger ones the model scales down itself anyway), and
    written without metadata such as a phone's GPS position. A picture with
    transparency stays PNG, everything else becomes JPEG. Animations keep their
    first frame. Decompression bombs (`max_pixels`) are refused before decoding.
    """

    def __init__(
        self, max_side: int = 1568, max_pixels: int = 50_000_000, quality: int = 85
    ) -> None:
        self._max_side = max_side
        self._max_pixels = max_pixels
        self._quality = quality

    def normalize(self, data: bytes) -> NormalizedImage:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(io.BytesIO(data), formats=FORMATS) as source:
                    if source.width * source.height > self._max_pixels:
                        raise InvalidImageError("the image has too many pixels")
                    source.seek(0)
                    image = ImageOps.exif_transpose(source.copy())
        except InvalidImageError:
            raise
        except (UnidentifiedImageError, Image.DecompressionBombError, Warning, OSError) as exc:
            raise InvalidImageError("not an image ai-os can read") from exc
        image.thumbnail((self._max_side, self._max_side), Image.Resampling.LANCZOS)
        transparent = image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info
        out = io.BytesIO()
        if transparent:
            image.convert("RGBA").save(out, "PNG", optimize=True)
            mime = "image/png"
        else:
            image.convert("RGB").save(out, "JPEG", quality=self._quality, optimize=True)
            mime = "image/jpeg"
        return NormalizedImage(
            mime_type=mime, data=out.getvalue(), width=image.width, height=image.height
        )

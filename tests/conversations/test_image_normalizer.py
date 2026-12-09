import io

import pytest
from PIL import Image

from aios.conversations.image_normalizer import ImageNormalizer
from aios.conversations.invalid_image_error import InvalidImageError


def _encoded(image: Image.Image, fmt: str, **options: object) -> bytes:
    out = io.BytesIO()
    image.save(out, fmt, **options)
    return out.getvalue()


def test_a_large_photo_is_scaled_down_to_jpeg_without_its_metadata() -> None:
    exif = Image.Exif()
    exif[0x010F] = "Phone maker"
    photo = _encoded(Image.new("RGB", (4000, 3000), "red"), "JPEG", exif=exif)

    result = ImageNormalizer().normalize(photo)

    assert result.mime_type == "image/jpeg"
    assert (result.width, result.height) == (1568, 1176)
    reopened = Image.open(io.BytesIO(result.data))
    assert reopened.size == (1568, 1176)
    assert not reopened.getexif()


def test_a_photo_is_turned_upright_by_its_orientation() -> None:
    exif = Image.Exif()
    exif[0x0112] = 6  # taken on its side
    photo = _encoded(Image.new("RGB", (400, 200), "blue"), "JPEG", exif=exif)

    result = ImageNormalizer().normalize(photo)

    assert (result.width, result.height) == (200, 400)


def test_a_transparent_screenshot_stays_png() -> None:
    shot = _encoded(Image.new("RGBA", (300, 200), (0, 0, 0, 0)), "PNG")

    result = ImageNormalizer().normalize(shot)

    assert result.mime_type == "image/png"
    assert (result.width, result.height) == (300, 200)


def test_what_is_not_an_image_is_refused() -> None:
    with pytest.raises(InvalidImageError):
        ImageNormalizer().normalize(b"<svg onload=alert(1)>")


def test_an_image_with_too_many_pixels_is_refused_before_decoding() -> None:
    big = _encoded(Image.new("L", (3000, 3000)), "PNG")

    with pytest.raises(InvalidImageError):
        ImageNormalizer(max_pixels=1_000_000).normalize(big)

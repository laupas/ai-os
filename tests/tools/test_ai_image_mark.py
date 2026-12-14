import io
import struct
import zlib

from PIL import Image

from aios.tools.ai_image_mark import SOURCE_TYPE, AiImageMark
from tests.fakes.fake_image_generator import tiny_png


def _chunk(kind: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(kind + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", crc)


def test_a_picture_gets_the_iptc_source_type_and_stays_a_valid_png() -> None:
    marked = AiImageMark().mark(tiny_png())
    assert SOURCE_TYPE.encode() in marked
    with Image.open(io.BytesIO(marked)) as image:
        image.load()  # checks every chunk's CRC
        assert image.size == (4, 4)
        assert image.info["Software"] == "ai-os (AI-generated)"
        assert "trainedAlgorithmicMedia" in image.info["XML:com.adobe.xmp"]


def test_marking_twice_adds_nothing() -> None:
    once = AiImageMark().mark(tiny_png())
    assert AiImageMark().mark(once) == once


def test_a_c2pa_signed_picture_is_left_byte_for_byte() -> None:
    png = tiny_png()
    header_end = 8 + 8 + 13 + 4
    signed = png[:header_end] + _chunk(b"caBX", b"manifest") + png[header_end:]
    assert AiImageMark().mark(signed) == signed


def test_another_format_becomes_a_marked_png() -> None:
    out = io.BytesIO()
    Image.new("RGB", (2, 2)).save(out, "JPEG")
    marked = AiImageMark().mark(out.getvalue())
    assert marked.startswith(b"\x89PNG") and SOURCE_TYPE.encode() in marked

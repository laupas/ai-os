import io
import struct
import zlib

from PIL import Image

from aios.tools.ai_content_mark import GENERATOR

SIGNATURE = b"\x89PNG\r\n\x1a\n"
SOURCE_TYPE = "http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia"
XMP = (
    '<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?>'
    '<x:xmpmeta xmlns:x="adobe:ns:meta/">'
    '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
    '<rdf:Description rdf:about=""'
    ' xmlns:Iptc4xmpExt="http://iptc.org/std/Iptc4xmpExt/2008-02-29/"'
    ' xmlns:xmp="http://ns.adobe.com/xap/1.0/"'
    f' Iptc4xmpExt:DigitalSourceType="{SOURCE_TYPE}"'
    f' xmp:CreatorTool="{GENERATOR}"/>'
    "</rdf:RDF></x:xmpmeta>"
    '<?xpacket end="w"?>'
)


class AiImageMark:
    """Marks a picture an agent made as AI-generated in a machine-readable way (EU AI
    Act, Art. 50(2)), as `AiContentMark` does for documents: IPTC's digital source
    type in the picture's XMP, and the generator in its `Software` text.

    A picture that carries a C2PA manifest (`caBX`, as OpenAI's do) already says so,
    signed; it is left byte for byte as it is, since adding anything would break
    that signature. The chunks go in after the header, so nothing is re-encoded."""

    def mark(self, png: bytes) -> bytes:
        if not png.startswith(SIGNATURE):
            png = self._as_png(png)
        if self._has_chunk(png, b"caBX") or SOURCE_TYPE.encode() in png:
            return png
        header_end = len(SIGNATURE) + 8 + struct.unpack(">I", png[8:12])[0] + 4
        xmp = b"XML:com.adobe.xmp\x00\x00\x00\x00\x00" + XMP.encode()
        software = b"Software\x00" + GENERATOR.encode()
        added = self._chunk(b"iTXt", xmp) + self._chunk(b"tEXt", software)
        return png[:header_end] + added + png[header_end:]

    @staticmethod
    def _chunk(kind: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(kind + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", crc)

    @staticmethod
    def _has_chunk(png: bytes, kind: bytes) -> bool:
        at = len(SIGNATURE)
        while at + 8 <= len(png):
            length = struct.unpack(">I", png[at : at + 4])[0]
            if png[at + 4 : at + 8] == kind:
                return True
            at += 12 + length
        return False

    @staticmethod
    def _as_png(data: bytes) -> bytes:
        with Image.open(io.BytesIO(data)) as image:
            out = io.BytesIO()
            image.save(out, "PNG")
            return out.getvalue()

import io
import logging

from aios.knowledge.extracted_unit import ExtractedUnit
from aios.knowledge.text_extractor import TextExtractor


class PdfExtractor(TextExtractor):
    """A PDF, one unit per page, so a citation can name the page. A scanned PDF has
    no text to read; it is reported, not read (no OCR)."""

    @property
    def extensions(self) -> tuple[str, ...]:
        return (".pdf",)

    def looks_right(self, data: bytes) -> bool:
        return data[:1024].lstrip().startswith(b"%PDF-")

    def extract(self, data: bytes) -> list[ExtractedUnit]:
        from pypdf import PdfReader
        from pypdf.errors import PdfReadError

        logging.getLogger("pypdf").setLevel(logging.ERROR)
        try:
            reader = PdfReader(io.BytesIO(data))
            if reader.is_encrypted and not reader.decrypt(""):
                raise ValueError("the PDF is protected by a password")
            units = []
            for number, page in enumerate(reader.pages, start=1):
                text = (page.extract_text() or "").strip()
                if text:
                    units.append(ExtractedUnit(text=text, page=number))
        except PdfReadError as exc:
            raise ValueError(f"not a readable PDF: {exc}") from exc
        if not units:
            raise ValueError("the PDF has no text (a scan? ai-os does not read scans)")
        return units

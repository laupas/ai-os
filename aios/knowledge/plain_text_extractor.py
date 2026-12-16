from aios.knowledge.extracted_unit import ExtractedUnit
from aios.knowledge.plain_text import PlainText
from aios.knowledge.text_extractor import TextExtractor


class PlainTextExtractor(TextExtractor):
    """A text file, as one unit; the chunker splits it at paragraphs."""

    @property
    def extensions(self) -> tuple[str, ...]:
        return (".txt",)

    def looks_right(self, data: bytes) -> bool:
        return PlainText.decode(data) is not None

    def extract(self, data: bytes) -> list[ExtractedUnit]:
        text = PlainText.decode(data)
        if text is None:
            raise ValueError("not UTF-8 text")
        text = text.replace("\r\n", "\n").strip()
        if not text:
            raise ValueError("the file has no text")
        return [ExtractedUnit(text=text)]

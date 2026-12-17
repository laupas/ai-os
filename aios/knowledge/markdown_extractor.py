import re

from aios.knowledge.extracted_unit import ExtractedUnit
from aios.knowledge.plain_text import PlainText
from aios.knowledge.text_extractor import TextExtractor

HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
FENCE = re.compile(r"^\s*(```|~~~)")
FRONT_MATTER = re.compile(r"\A---\n.*?\n---\n", re.DOTALL)


class MarkdownExtractor(TextExtractor):
    """Markdown, one unit per heading, so a citation can name the section. Headings
    inside code blocks are text; front matter is left out."""

    @property
    def extensions(self) -> tuple[str, ...]:
        return (".md", ".markdown")

    def looks_right(self, data: bytes) -> bool:
        return PlainText.decode(data) is not None

    def extract(self, data: bytes) -> list[ExtractedUnit]:
        text = PlainText.decode(data)
        if text is None:
            raise ValueError("not UTF-8 text")
        text = FRONT_MATTER.sub("", text.replace("\r\n", "\n"))
        units: list[ExtractedUnit] = []
        section: str | None = None
        lines: list[str] = []
        fenced = False
        for line in text.split("\n"):
            if FENCE.match(line):
                fenced = not fenced
            heading = None if fenced else HEADING.match(line)
            if heading:
                self._close(units, section, lines)
                section, lines = heading.group(2), [line]
            else:
                lines.append(line)
        self._close(units, section, lines)
        if not units:
            raise ValueError("the file has no text")
        return units

    @staticmethod
    def _close(units: list[ExtractedUnit], section: str | None, lines: list[str]) -> None:
        text = "\n".join(lines).strip()
        if text:
            units.append(ExtractedUnit(text=text, section=section))

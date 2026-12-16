import io
import re
import zipfile
from xml.etree import ElementTree

from aios.knowledge.extracted_unit import ExtractedUnit
from aios.knowledge.text_extractor import TextExtractor

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MAX_XML_BYTES = 64 * 1024**2
# Word stores built-in style names in English, whatever language it runs in.
HEADING = re.compile(r"^(heading \d|title)$", re.IGNORECASE)


class DocxExtractor(TextExtractor):
    """A Word document, one unit per heading, so a citation can name the section.
    Read with the standard library: paragraphs and tables of `word/document.xml`,
    headings told by their style (`styles.xml`) or outline level."""

    @property
    def extensions(self) -> tuple[str, ...]:
        return (".docx",)

    def looks_right(self, data: bytes) -> bool:
        if not data.startswith(b"PK\x03\x04"):
            return False
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                return "word/document.xml" in archive.namelist()
        except zipfile.BadZipFile:
            return False

    def extract(self, data: bytes) -> list[ExtractedUnit]:
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                document = self._xml(archive, "word/document.xml")
                styles = self._heading_styles(archive)
        except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as exc:
            raise ValueError(f"not a readable Word document: {exc}") from exc
        body = document.find(f"{W}body")
        if body is None:
            raise ValueError("the Word document has no body")
        units: list[ExtractedUnit] = []
        section: str | None = None
        lines: list[str] = []
        for element in body:
            if element.tag == f"{W}p":
                text = self._text(element).strip()
                if text and self._is_heading(element, styles):
                    self._close(units, section, lines)
                    section, lines = text, [text]
                elif text:
                    lines.append(text)
            elif element.tag == f"{W}tbl":
                lines += self._table(element)
        self._close(units, section, lines)
        if not units:
            raise ValueError("the Word document has no text")
        return units

    @staticmethod
    def _xml(archive: zipfile.ZipFile, name: str) -> ElementTree.Element:
        info = archive.getinfo(name)
        if info.file_size > MAX_XML_BYTES:
            raise ValueError(f"{name} is too large")
        return ElementTree.fromstring(archive.read(name))

    def _heading_styles(self, archive: zipfile.ZipFile) -> set[str]:
        if "word/styles.xml" not in archive.namelist():
            return set()
        headings = set()
        for style in self._xml(archive, "word/styles.xml").iter(f"{W}style"):
            name = style.find(f"{W}name")
            outline = style.find(f"{W}pPr/{W}outlineLvl")
            if (name is not None and HEADING.match(name.get(f"{W}val", ""))) or (
                outline is not None
            ):
                headings.add(style.get(f"{W}styleId", ""))
        return headings

    @staticmethod
    def _is_heading(paragraph: ElementTree.Element, styles: set[str]) -> bool:
        style = paragraph.find(f"{W}pPr/{W}pStyle")
        if style is not None and style.get(f"{W}val") in styles:
            return True
        return paragraph.find(f"{W}pPr/{W}outlineLvl") is not None

    @staticmethod
    def _text(element: ElementTree.Element) -> str:
        parts = []
        for node in element.iter():
            if node.tag == f"{W}t" and node.text:
                parts.append(node.text)
            elif node.tag == f"{W}tab":
                parts.append("\t")
            elif node.tag in (f"{W}br", f"{W}cr"):
                parts.append("\n")
        return "".join(parts)

    def _table(self, table: ElementTree.Element) -> list[str]:
        rows = []
        for row in table.iter(f"{W}tr"):
            cells = [self._text(cell).strip() for cell in row.findall(f"{W}tc")]
            if any(cells):
                rows.append(" | ".join(cells))
        return rows

    @staticmethod
    def _close(units: list[ExtractedUnit], section: str | None, lines: list[str]) -> None:
        text = "\n".join(lines).strip()
        if text:
            units.append(ExtractedUnit(text=text, section=section))

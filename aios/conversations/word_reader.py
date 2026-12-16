import re
from typing import Any

from aios.conversations.document_error import DocumentError
from aios.conversations.document_reader import MAX_CHARS
from aios.conversations.office_archive import OfficeArchive
from aios.entities.artifacts.artifact_format import ArtifactFormat

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
HEADING = re.compile(r"heading (\d)")


class WordReader:
    """Turns a Word document (.docx) into text the agent can read: its paragraphs in
    order, headings marked with `#` like Markdown, list items with `-`, tables as
    rows of cells split by `|`, and the comments people left at the end. Deleted
    text of tracked changes is left out, inserted text is read. Long documents are
    cut at `MAX_CHARS`, saying so."""

    format = ArtifactFormat.DOCX

    def readable(self, data: bytes, name: str = "") -> bool:
        try:
            OfficeArchive.open(data, "word/document.xml").close()
        except DocumentError:
            return False
        return True

    def text(self, data: bytes, title: str = "document") -> str:
        with OfficeArchive.open(data, "word/document.xml") as archive:
            document = OfficeArchive.xml(archive, "word/document.xml")
            styles = self._headings(OfficeArchive.xml(archive, "word/styles.xml"))
            comments = OfficeArchive.xml(archive, "word/comments.xml")
        body = document.find(f"{W}body") if document is not None else None
        lines = [f'Word document "{title}".', ""]
        used = len(lines[0])
        cut = False
        for line in self._blocks(body, styles) if body is not None else []:
            if used + len(line) + 1 > MAX_CHARS - 200:
                cut = True
                break
            lines.append(line)
            used += len(line) + 1
        if cut:
            lines.append("[The rest of the document is left out: it is too long.]")
        elif comments is not None:
            notes = [self._comment(c) for c in comments.iter(f"{W}comment")]
            notes = [n for n in notes if n]
            if notes and used + sum(len(n) for n in notes) < MAX_CHARS:
                lines += ["", "Comments:", *notes]
        return "\n".join(lines)

    def _blocks(self, parent: Any, styles: dict[str, int]) -> list[str]:
        out: list[str] = []
        for child in parent:
            if child.tag == f"{W}p":
                line = self._paragraph(child, styles)
                if line:
                    out.append(line)
            elif child.tag == f"{W}tbl":
                out += self._table(child)
            elif child.tag == f"{W}sdt":
                content = child.find(f"{W}sdtContent")
                if content is not None:
                    out += self._blocks(content, styles)
        return out

    def _paragraph(self, p: Any, styles: dict[str, int]) -> str:
        text = self._text(p).strip()
        if not text:
            return ""
        props = p.find(f"{W}pPr")
        if props is not None:
            style = props.find(f"{W}pStyle")
            level = styles.get(style.get(f"{W}val", "")) if style is not None else None
            outline = props.find(f"{W}outlineLvl")
            if level is None and outline is not None:
                level = int(outline.get(f"{W}val", "8")) + 1
            if level is not None and level <= 6:
                return f"{'#' * level} {text}"
            numbering = props.find(f"{W}numPr")
            if numbering is not None:
                depth = numbering.find(f"{W}ilvl")
                indent = int(depth.get(f"{W}val", "0")) if depth is not None else 0
                return f"{'  ' * indent}- {text}"
        return text

    def _table(self, table: Any) -> list[str]:
        rows: list[str] = []
        for row in table.iter(f"{W}tr"):
            cells = [
                " ".join(t for t in (self._text(p).strip() for p in cell.iter(f"{W}p")) if t)
                for cell in row.findall(f"{W}tc")
            ]
            if any(cells):
                rows.append("| " + " | ".join(cells) + " |")
        return rows

    def _comment(self, comment: Any) -> str:
        text = " ".join(t for t in (self._text(p).strip() for p in comment.iter(f"{W}p")) if t)
        author = comment.get(f"{W}author", "")
        return f"- {author}: {text}" if author and text else (f"- {text}" if text else "")

    @staticmethod
    def _text(p: Any) -> str:
        parts: list[str] = []
        for node in p.iter():
            if node.tag == f"{W}t" and node.text:
                parts.append(node.text)
            elif node.tag == f"{W}tab":
                parts.append("\t")
            elif node.tag in (f"{W}br", f"{W}cr"):
                parts.append("\n")
        return "".join(parts)

    @staticmethod
    def _headings(styles: Any) -> dict[str, int]:
        """Style id to heading level. The id is the user's language (`berschrift1`
        in a German Word), the built-in name is always English (`heading 1`)."""
        levels: dict[str, int] = {}
        if styles is None:
            return levels
        for style in styles.iter(f"{W}style"):
            name_node = style.find(f"{W}name")
            name = (name_node.get(f"{W}val", "") if name_node is not None else "").lower()
            match = HEADING.fullmatch(name)
            if match:
                levels[style.get(f"{W}styleId", "")] = int(match.group(1))
            elif name == "title":
                levels[style.get(f"{W}styleId", "")] = 1
        return levels

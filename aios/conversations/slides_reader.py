import posixpath
import zipfile
from typing import Any

from aios.conversations.document_error import DocumentError
from aios.conversations.document_reader import MAX_CHARS
from aios.conversations.office_archive import OfficeArchive
from aios.entities.artifacts.artifact_format import ArtifactFormat

P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PR = "{http://schemas.openxmlformats.org/package/2006/relationships}"
PRESENTATION = "ppt/presentation.xml"


class SlidesReader:
    """Turns a PowerPoint presentation (.pptx) into text the agent can read: each
    slide in the order shown, numbered, with the text of its shapes and tables and
    the speaker notes under it. Pictures and charts are not read. Long
    presentations are cut at `MAX_CHARS`, saying so."""

    format = ArtifactFormat.PPTX

    def readable(self, data: bytes, name: str = "") -> bool:
        try:
            OfficeArchive.open(data, PRESENTATION).close()
        except DocumentError:
            return False
        return True

    def text(self, data: bytes, title: str = "presentation") -> str:
        with OfficeArchive.open(data, PRESENTATION) as archive:
            slides = self._slides(archive)
            head = f'PowerPoint presentation "{title}", {len(slides)} slide(s).'
            parts = [head]
            used = len(head)
            for number, part in enumerate(slides, start=1):
                block = self._slide(archive, part, number)
                if used + len(block) + 2 > MAX_CHARS - 200:
                    parts.append("[The rest of the presentation is left out: it is too long.]")
                    break
                parts.append(block)
                used += len(block) + 2
        return "\n\n".join(parts)

    def _slides(self, archive: zipfile.ZipFile) -> list[str]:
        """The slide parts in the order the presentation shows them."""
        presentation = OfficeArchive.xml(archive, PRESENTATION)
        targets = self._relations(archive, PRESENTATION)
        order = presentation.find(f"{P}sldIdLst") if presentation is not None else None
        if order is None:
            return []
        slides = [targets.get(s.get(f"{R}id", ""), "") for s in order]
        return [s for s in slides if s in archive.namelist()]

    def _slide(self, archive: zipfile.ZipFile, part: str, number: int) -> str:
        lines = [f"Slide {number}:"]
        lines += self._paragraphs(OfficeArchive.xml(archive, part))
        notes = next(
            (t for k, t in self._relations(archive, part, kinds=True).items() if k == "notes"),
            None,
        )
        if notes:
            said = self._paragraphs(OfficeArchive.xml(archive, notes), body_only=True)
            if said:
                lines += ["Notes:", *said]
        return "\n".join(lines)

    @staticmethod
    def _paragraphs(root: Any, body_only: bool = False) -> list[str]:
        if root is None:
            return []
        lines: list[str] = []
        for shape in root.iter(f"{P}sp") if body_only else [root]:
            if body_only:
                placeholder = shape.find(f"{P}nvSpPr/{P}nvPr/{P}ph")
                if placeholder is None or placeholder.get("type") != "body":
                    continue
            for paragraph in shape.iter(f"{A}p"):
                text = "".join(
                    (n.text or "") if n.tag == f"{A}t" else "\n"
                    for n in paragraph.iter()
                    if n.tag in (f"{A}t", f"{A}br")
                ).strip()
                if text:
                    lines.append(text)
        return lines

    @staticmethod
    def _relations(archive: zipfile.ZipFile, part: str, kinds: bool = False) -> dict[str, str]:
        """A part's relationships, id (or, with `kinds`, `notes`) to the part named."""
        folder, name = posixpath.split(part)
        root = OfficeArchive.xml(archive, f"{folder}/_rels/{name}.rels")
        found: dict[str, str] = {}
        for relation in root.iter(f"{PR}Relationship") if root is not None else []:
            target = relation.get("Target", "")
            if relation.get("TargetMode") == "External" or not target:
                continue
            resolved = (
                target.lstrip("/")
                if target.startswith("/")
                else posixpath.normpath(posixpath.join(folder, target))
            )
            if kinds:
                if relation.get("Type", "").endswith("/notesSlide"):
                    found["notes"] = resolved
            else:
                found[relation.get("Id", "")] = resolved
        return found

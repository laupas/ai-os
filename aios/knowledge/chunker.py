import re

from aios.knowledge.chunk import Chunk
from aios.knowledge.extracted_unit import ExtractedUnit

PARAGRAPH = re.compile(r"\n\s*\n")


class Chunker:
    """Cuts units into passages of about `size` characters, at paragraph breaks
    where it can and at storages where it must, each starting with the last
    `overlap` characters of the one before, so a sentence across the cut is found
    either way. A passage never spans two units: its page or section stays exact."""

    def __init__(self, size: int = 1500, overlap: int = 200) -> None:
        if overlap >= size:
            raise ValueError("overlap must be smaller than size")
        self._size = size
        self._overlap = overlap

    def chunks(self, units: list[ExtractedUnit]) -> list[Chunk]:
        return [
            Chunk(text=text, page=unit.page, section=unit.section)
            for unit in units
            for text in self._split(unit.text.strip())
        ]

    def _split(self, text: str) -> list[str]:
        if not text:
            return []
        if len(text) <= self._size:
            return [text]
        pieces = [p.strip() for p in PARAGRAPH.split(text) if p.strip()]
        out: list[str] = []
        current = ""
        for piece in (part for p in pieces for part in self._hard(p)):
            joined = f"{current}\n\n{piece}" if current else piece
            if len(joined) <= self._size:
                current = joined
                continue
            if current:
                out.append(current)
                current = f"{self._tail(current)}\n\n{piece}".strip()
            else:
                current = piece
        if current:
            out.append(current)
        return out

    def _hard(self, paragraph: str) -> list[str]:
        """A paragraph longer than a passage, cut at storages."""
        room = self._size - self._overlap
        parts = []
        while len(paragraph) > room:
            cut = paragraph.rfind(" ", 0, room)
            cut = cut if cut > room // 2 else room
            parts.append(paragraph[:cut].strip())
            paragraph = paragraph[cut:].strip()
        if paragraph:
            parts.append(paragraph)
        return parts

    def _tail(self, text: str) -> str:
        if len(text) <= self._overlap:
            return text
        tail = text[-self._overlap :]
        storage = tail.find(" ")
        return tail[storage + 1 :] if 0 <= storage < len(tail) - 1 else tail

import asyncio
from pathlib import PurePosixPath

from aios.knowledge.extractor_registry import ExtractorRegistry
from aios.knowledge.plain_text import PlainText
from aios.spaces.space_files import SpaceFiles
from aios.spaces.space_text import SpaceText

TEXT_KINDS = (".csv", ".json", ".html", ".htm", ".xml", ".yaml", ".yml", ".log", ".tsv")


class SpaceReader:
    """A file of a space as text for an agent: PDF, Word, Markdown and text through
    the knowledge extractors (a PDF page by page), other text files as they are.
    Anything else is said to be unreadable rather than guessed at."""

    def __init__(self, files: SpaceFiles, extractors: ExtractorRegistry) -> None:
        self._files = files
        self._extractors = extractors

    async def text(self, space: str, path: str) -> SpaceText:
        data = await self._files.read(space, path)
        return await asyncio.to_thread(self._text, path, data)

    def _text(self, path: str, data: bytes) -> SpaceText:
        extractor = self._extractors.for_name(path)
        if extractor is not None:
            if not extractor.looks_right(data):
                return SpaceText(problem="the file is not what its name says")
            try:
                units = extractor.extract(data)
            except ValueError as exc:
                return SpaceText(problem=str(exc))
            parts = [
                (f"[page {u.page}]\n" if u.page else f"[{u.section}]\n" if u.section else "")
                + u.text
                for u in units
            ]
            return SpaceText(text="\n\n".join(parts))
        if PurePosixPath(path).suffix.lower() in TEXT_KINDS:
            text = PlainText.decode(data)
            if text is not None:
                return SpaceText(text=text)
        return SpaceText(problem=f"ai-os cannot read this kind of file as text ({len(data)} bytes)")

from pathlib import PurePosixPath

from aios.knowledge.text_extractor import TextExtractor


class ExtractorRegistry:
    """Which extractor reads a file, by the ending of its name."""

    def __init__(self, extractors: list[TextExtractor]) -> None:
        self._by_extension = {ext: e for e in extractors for ext in e.extensions}

    def for_name(self, name: str) -> TextExtractor | None:
        return self._by_extension.get(PurePosixPath(name).suffix.lower())

    @property
    def extensions(self) -> list[str]:
        return sorted(self._by_extension)

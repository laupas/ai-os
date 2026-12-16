from abc import ABC, abstractmethod

from aios.knowledge.extracted_unit import ExtractedUnit


class TextExtractor(ABC):
    """Reads the text out of one kind of document. Blocking: run it in a thread.
    A new kind is a class here and an entry in `ExtractorRegistry`."""

    @property
    @abstractmethod
    def extensions(self) -> tuple[str, ...]:
        """File name endings it reads, lower case with the dot."""

    @abstractmethod
    def looks_right(self, data: bytes) -> bool:
        """Whether the bytes are this kind at all, whatever the name says."""

    @abstractmethod
    def extract(self, data: bytes) -> list[ExtractedUnit]:
        """Raises `ValueError` with a reason a person can read when it cannot."""

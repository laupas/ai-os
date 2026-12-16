from typing import Protocol

from aios.entities.artifacts.artifact_format import ArtifactFormat

MAX_CHARS = 300_000
"""What the agent reads of one document at most."""


class DocumentReader(Protocol):
    """Turns one kind of document into text the agent can read, since Claude reads
    PDFs and pictures but no Office files."""

    format: ArtifactFormat

    def readable(self, data: bytes, name: str) -> bool:
        """Whether `data` really is this kind of document. `name` decides only where
        the bytes cannot (a text file)."""
        ...

    def text(self, data: bytes, title: str) -> str:
        """Raises `DocumentError` for what cannot be read."""
        ...

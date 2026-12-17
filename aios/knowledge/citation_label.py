import re

from aios.knowledge.stored_chunk import StoredChunk

UNSAFE = re.compile(r"[\x00-\x1f\x7f`<>\[\]\"]+")
MAX = 200


class CitationLabel:
    """How a passage is named above its fence: document, page or section, link.
    Names and links come from files and folders anyone with write access to a
    source chose, so they are cleaned the way the passage itself is fenced: no line
    breaks, backticks, brackets or quotes, and no more than 200 characters each."""

    @classmethod
    def of(cls, number: int, chunk: StoredChunk) -> str:
        parts = [f'[{number}] "{cls.clean(chunk.name)}"']
        if chunk.page is not None:
            parts.append(f"page {chunk.page}")
        if chunk.section:
            parts.append(f"section {cls.clean(chunk.section)}")
        if chunk.link and chunk.link.lower().startswith(("https://", "http://")):
            parts.append(f"link {cls.clean(chunk.link).replace(' ', '%20')}")
        return ", ".join(parts)

    @staticmethod
    def clean(text: str) -> str:
        text = UNSAFE.sub(" ", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text if len(text) <= MAX else text[: MAX - 1] + "…"

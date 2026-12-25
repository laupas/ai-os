from abc import ABC, abstractmethod


class Synthesizer(ABC):
    """Turns a reply's text into spoken audio (MP3)."""

    @abstractmethod
    def is_available(self) -> bool: ...

    @abstractmethod
    async def synthesize(self, text: str, voice: str) -> bytes:
        """The spoken audio for `text` in `voice`, as MP3 bytes."""

from aios.synthesis.synthesizer import Synthesizer


class FakeSynthesizer(Synthesizer):
    """Answers every text with fixed audio and keeps what it was asked to say."""

    def __init__(self, audio: bytes = b"ID3fake-mp3", available: bool = True) -> None:
        self._audio = audio
        self._available = available
        self.calls: list[tuple[str, str]] = []

    def is_available(self) -> bool:
        return self._available

    async def synthesize(self, text: str, voice: str) -> bytes:
        self.calls.append((text, voice))
        return self._audio

from pathlib import Path
from typing import Any

from aios.transcription.whisper_engine import WhisperEngine


class FakeWhisperEngine(WhisperEngine):
    """Loads nothing; answers every recording with a fixed text and counts loads."""

    def __init__(self, text: str = "local words") -> None:
        self._text = text
        self.loaded: list[Path] = []
        self.runs: list[tuple[bytes, str | None]] = []

    def load(self, path: Path) -> Any:
        self.loaded.append(path)
        return path.name

    def run(self, model: Any, audio: bytes, language: str | None) -> str:
        self.runs.append((audio, language))
        return self._text


def fake_fetch(repo: str, target: Path) -> None:
    """A download that writes the one file a model must have."""
    (target / "model.bin").write_bytes(b"weights of " + repo.encode())

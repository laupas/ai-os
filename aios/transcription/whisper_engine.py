import io
import os
from pathlib import Path
from typing import Any

RATE = 16000


class WhisperEngine:
    """faster-whisper on the CPU: loads a downloaded model and writes out a recording.
    Imported only when used, so nothing is loaded while transcription is elsewhere.

    The audio (webm, ogg, m4a, wav, …) is decoded here with PyAV rather than by
    faster-whisper, whose decoder passes an argument newer PyAV no longer takes."""

    def load(self, path: Path) -> Any:
        from faster_whisper import WhisperModel

        # Half the cores at most: the agents' CLIs run in the same container.
        threads = max(1, min((os.cpu_count() or 4) // 2, 8))
        return WhisperModel(str(path), device="cpu", compute_type="int8", cpu_threads=threads)

    def run(self, model: Any, audio: bytes, language: str | None) -> str:
        samples = self._decode(audio)
        if not samples.size:
            return ""
        segments, _ = model.transcribe(
            samples, language=language or None, vad_filter=True, beam_size=5
        )
        return " ".join(segment.text.strip() for segment in segments).strip()

    @staticmethod
    def _decode(audio: bytes) -> Any:
        """Mono float32 at 16 kHz, what Whisper listens to."""
        import av
        import numpy as np

        resampler = av.AudioResampler(format="s16", layout="mono", rate=RATE)
        chunks = []
        with av.open(io.BytesIO(audio), mode="r") as container:
            for frame in container.decode(audio=0):
                chunks.extend(f.to_ndarray() for f in resampler.resample(frame))
            chunks.extend(f.to_ndarray() for f in resampler.resample(None))
        if not chunks:
            return np.zeros(0, dtype=np.float32)
        return np.concatenate(chunks, axis=1).flatten().astype(np.float32) / 32768.0

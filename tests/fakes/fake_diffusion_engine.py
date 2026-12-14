from pathlib import Path
from typing import Any

from aios.imaging.diffusion_engine import DiffusionEngine
from aios.imaging.image_request import ImageRequest
from aios.imaging.local_image_model_spec import LocalImageModelSpec
from tests.fakes.fake_image_generator import tiny_png


class FakeDiffusionEngine(DiffusionEngine):
    """Loads and draws nothing real; counts loads and keeps the requests."""

    def __init__(self, installed: bool = True) -> None:
        self.installed = installed
        self.loads: list[str] = []
        self.drawn: list[tuple[str, ImageRequest]] = []

    def is_installed(self) -> bool:
        return self.installed

    def load(self, spec: LocalImageModelSpec, path: Path) -> Any:
        self.loads.append(spec.name)
        return spec.name

    def draw(self, model: Any, spec: LocalImageModelSpec, request: ImageRequest) -> bytes:
        self.drawn.append((model, request))
        return tiny_png()


def fake_image_fetch(repo: str, path: str, target: Path) -> None:
    """Stands in for the Hugging Face download: writes a small file."""
    target.write_bytes(f"{repo}/{path}".encode())

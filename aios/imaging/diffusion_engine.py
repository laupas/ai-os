import importlib.util
import io
import math
import os
import random
from pathlib import Path
from typing import Any

from aios.imaging.image_request import ImageRequest
from aios.imaging.image_shape import ImageShape
from aios.imaging.local_image_model_spec import LocalImageModelSpec

# What these models were trained on: 512 px, other sides in steps of 64.
SIZES = {
    ImageShape.SQUARE: (512, 512),
    ImageShape.PORTRAIT: (448, 640),
    ImageShape.LANDSCAPE: (640, 448),
}
# How much of a picture to change is redrawn: enough to follow the prompt, little
# enough to keep what it shows.
CHANGE_STRENGTH = 0.6


class DiffusionEngine:
    """stable-diffusion.cpp on the CPU: loads a downloaded image model and draws.
    Imported only when used, so nothing is loaded while pictures come from a
    service; and the image may come without it (`is_installed`).

    Weights are quantized to 8 bits while loading (half the memory, barely a
    difference to see), and TAESD decodes the result in seconds."""

    def is_installed(self) -> bool:
        return importlib.util.find_spec("stable_diffusion_cpp") is not None

    def load(self, spec: LocalImageModelSpec, path: Path) -> Any:
        from stable_diffusion_cpp import StableDiffusion

        lora = path / "lora"
        return StableDiffusion(
            model_path=str(path / "model.safetensors"),
            taesd_path=str(path / "taesd.safetensors"),
            lora_model_dir=str(lora) if lora.is_dir() else "",
            n_threads=self.threads(),
            wtype="q8_0",
            verbose=False,
        )

    def draw(self, model: Any, spec: LocalImageModelSpec, request: ImageRequest) -> bytes:
        from PIL import Image

        width, height = SIZES[request.shape]
        steps = spec.steps[request.quality]
        source = None
        if request.source is not None:
            with Image.open(io.BytesIO(request.source)) as picture:
                source = picture.convert("RGB").resize((width, height), Image.Resampling.LANCZOS)
            # Only that part of the steps runs: at least one must.
            steps = max(steps, math.ceil(1 / CHANGE_STRENGTH), 2)
        images = model.generate_image(
            prompt=request.prompt + spec.prompt_suffix,
            init_image=source,
            strength=CHANGE_STRENGTH,
            width=width,
            height=height,
            cfg_scale=1.0,
            sample_method=spec.sampler,
            sample_steps=steps,
            seed=random.randint(0, 2**31 - 1),
        )
        out = io.BytesIO()
        images[0].save(out, "PNG")
        return out.getvalue()

    @staticmethod
    def threads() -> int:
        """The physical cores, about: hyperthreads add nothing here, and a few
        logical ones stay free for ai-os itself."""
        return max(1, (os.cpu_count() or 2) // 2)

from pydantic import BaseModel

from aios.imaging.image_quality import ImageQuality
from aios.imaging.local_image_model_file import LocalImageModelFile


class LocalImageModelSpec(BaseModel):
    """An image model ai-os offers to download for drawing inside the container,
    with how stable-diffusion.cpp runs it."""

    name: str
    files: list[LocalImageModelFile]
    size_mb: int
    """About what the download takes on disk."""
    note: str
    licence: str
    steps: dict[ImageQuality, int]
    """Sampling steps by quality: these models need few."""
    sampler: str
    prompt_suffix: str = ""
    """What goes after the prompt, e.g. the LoRA that makes few steps enough."""

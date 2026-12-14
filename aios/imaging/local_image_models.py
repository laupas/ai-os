import asyncio
import logging
import os
import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path

from aios.imaging.image_quality import ImageQuality as Q
from aios.imaging.local_image_model_error import LocalImageModelError
from aios.imaging.local_image_model_file import LocalImageModelFile as F
from aios.imaging.local_image_model_spec import LocalImageModelSpec
from aios.imaging.local_image_model_state import LocalImageModelState

log = logging.getLogger(__name__)

READY = ".ready"
STABILITY = "Stability AI Community License: free only below USD 1M annual revenue"
TAESD = F(
    repo="madebyollin/taesd",
    path="diffusion_pytorch_model.safetensors",
    saved_as="taesd.safetensors",
)


def _from_hub(repo: str, path: str, target: Path) -> None:
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    from huggingface_hub import hf_hub_download

    fetched = hf_hub_download(repo, path, local_dir=target.parent / f".{target.name}.hub")
    shutil.move(fetched, target)


class LocalImageModels:
    """The image models for drawing inside the container, in the data dir: never
    part of the image, downloaded and deleted by an administrator (Settings →
    Images), like `LocalModels` for Voice. Each is the original weights from their
    publisher plus TAESD, a small decoder that makes the last step seconds instead
    of half a minute. A model counts only once its download finished."""

    CATALOG = (
        LocalImageModelSpec(
            name="sd-turbo",
            files=[
                F(
                    repo="stabilityai/sd-turbo",
                    path="sd_turbo.safetensors",
                    saved_as="model.safetensors",
                ),
                TAESD,
            ],
            size_mb=5230,
            note="fastest: about 15 to 30 s a picture, 3 GB of memory",
            licence=STABILITY,
            steps={Q.LOW: 1, Q.MEDIUM: 2, Q.HIGH: 4},
            sampler="euler_a",
        ),
        LocalImageModelSpec(
            name="sdxl-turbo",
            files=[
                F(
                    repo="stabilityai/sdxl-turbo",
                    path="sd_xl_turbo_1.0_fp16.safetensors",
                    saved_as="model.safetensors",
                ),
                F(
                    repo="madebyollin/taesdxl",
                    path="diffusion_pytorch_model.safetensors",
                    saved_as="taesd.safetensors",
                ),
            ],
            size_mb=6950,
            note="best quality inside ai-os: about 30 to 60 s a picture, 5 GB of memory",
            licence=STABILITY,
            steps={Q.LOW: 1, Q.MEDIUM: 2, Q.HIGH: 4},
            sampler="euler_a",
        ),
        LocalImageModelSpec(
            name="sd15-lcm",
            files=[
                F(
                    repo="stable-diffusion-v1-5/stable-diffusion-v1-5",
                    path="v1-5-pruned-emaonly.safetensors",
                    saved_as="model.safetensors",
                ),
                F(
                    repo="latent-consistency/lcm-lora-sdv1-5",
                    path="pytorch_lora_weights.safetensors",
                    saved_as="lora/lcm.safetensors",
                ),
                TAESD,
            ],
            size_mb=4410,
            note="Stable Diffusion 1.5 with LCM: about 40 to 80 s a picture, 2.5 GB of memory",
            licence="CreativeML OpenRAIL-M: commercial use allowed",
            steps={Q.LOW: 4, Q.MEDIUM: 6, Q.HIGH: 8},
            sampler="lcm",
            prompt_suffix="<lora:lcm:1>",
        ),
    )
    DEFAULT = "sd-turbo"

    def __init__(
        self, directory: Path, fetch: Callable[[str, str, Path], None] = _from_hub
    ) -> None:
        self._dir = Path(directory)
        self._fetch = fetch
        # Downloads land here first: partial files and renames fail on a network
        # share or a host mount as the data dir, a local temp dir is safe.
        self._staging = Path(tempfile.gettempdir()) / "aios-image-models"
        self._downloads: dict[str, asyncio.Task] = {}
        self._errors: dict[str, str] = {}

    def spec(self, name: str) -> LocalImageModelSpec:
        for spec in self.CATALOG:
            if spec.name == name:
                return spec
        raise LocalImageModelError(f"there is no local image model {name!r}")

    def path_of(self, name: str) -> Path:
        return self._dir / self.spec(name).name

    def is_ready(self, name: str) -> bool:
        try:
            return (self.path_of(name) / READY).is_file()
        except LocalImageModelError:
            return False

    def states(self) -> list[LocalImageModelState]:
        return [self.state(spec.name) for spec in self.CATALOG]

    def state(self, name: str) -> LocalImageModelState:
        spec = self.spec(name)
        state = LocalImageModelState(
            name=spec.name,
            size_mb=spec.size_mb,
            note=spec.note,
            licence=spec.licence,
            state="missing",
        )
        if name in self._downloads:
            state.state = "downloading"
            state.downloaded_mb = self._megabytes(self._staging / name)
        elif self.is_ready(name):
            state.state = "ready"
            state.downloaded_mb = self._megabytes(self.path_of(name))
        elif name in self._errors:
            state.state = "failed"
            state.error = self._errors[name]
        return state

    def download(self, name: str) -> LocalImageModelState:
        """Starts the download in the background; the state shows how far it got."""
        spec = self.spec(name)
        if name not in self._downloads and not self.is_ready(name):
            self._errors.pop(name, None)
            self._downloads[name] = asyncio.create_task(self._download(spec))
        return self.state(name)

    async def wait(self, name: str) -> None:
        task = self._downloads.get(name)
        if task:
            await asyncio.shield(task)

    def delete(self, name: str) -> LocalImageModelState:
        if name in self._downloads:
            raise LocalImageModelError(f"{name} is still downloading")
        shutil.rmtree(self.path_of(name), ignore_errors=True)
        self._errors.pop(name, None)
        log.info("local image model %s deleted", name)
        return self.state(name)

    async def _download(self, spec: LocalImageModelSpec) -> None:
        target = self.path_of(spec.name)
        staging = self._staging / spec.name
        log.info("downloading local image model %s", spec.name)
        try:
            shutil.rmtree(staging, ignore_errors=True)
            shutil.rmtree(target, ignore_errors=True)
            staging.mkdir(parents=True)
            for file in spec.files:
                destination = staging / file.saved_as
                destination.parent.mkdir(parents=True, exist_ok=True)
                await asyncio.to_thread(self._fetch, file.repo, file.path, destination)
                if not destination.is_file():
                    raise LocalImageModelError(f"the download has no {file.saved_as}")
            await asyncio.to_thread(self._move, staging, target, spec)
            (target / READY).touch()
            log.info("local image model %s ready", spec.name)
        except Exception as exc:  # noqa: BLE001 - any failure is shown on the settings page
            log.warning("downloading local image model %s failed: %s", spec.name, exc)
            self._errors[spec.name] = str(exc) or type(exc).__name__
            shutil.rmtree(target, ignore_errors=True)
        finally:
            shutil.rmtree(staging, ignore_errors=True)
            self._downloads.pop(spec.name, None)

    @staticmethod
    def _move(staging: Path, target: Path, spec: LocalImageModelSpec) -> None:
        """The model's files, without the hub's bookkeeping, into the data dir."""
        for file in spec.files:
            destination = target / file.saved_as
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(staging / file.saved_as, destination)

    @staticmethod
    def _megabytes(path: Path) -> int:
        if not path.is_dir():
            return 0
        total = sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
        return total // 1_000_000

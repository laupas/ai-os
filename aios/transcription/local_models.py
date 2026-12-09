import asyncio
import logging
import os
import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path

from aios.transcription.local_model_error import LocalModelError
from aios.transcription.local_model_spec import LocalModelSpec
from aios.transcription.local_model_state import LocalModelState

log = logging.getLogger(__name__)

# What faster-whisper needs of a model repository; the rest is left on the hub.
FILES = ["config.json", "preprocessor_config.json", "model.bin", "tokenizer.json", "vocabulary.*"]
READY = ".ready"


def _from_hub(repo: str, target: Path) -> None:
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    from huggingface_hub import snapshot_download

    snapshot_download(repo, local_dir=target, allow_patterns=FILES)


class LocalModels:
    """The Whisper models for local transcription, in the data dir: never part of the
    image, downloaded and deleted by an administrator (Settings → Voice). A model
    counts only once its download finished; a failed one is removed again."""

    CATALOG = (
        LocalModelSpec(
            name="tiny",
            repo="Systran/faster-whisper-tiny",
            size_mb=75,
            note="fastest, rough",
        ),
        LocalModelSpec(
            name="base",
            repo="Systran/faster-whisper-base",
            size_mb=145,
            note="fast, fine for clear speech",
        ),
        LocalModelSpec(
            name="small",
            repo="Systran/faster-whisper-small",
            size_mb=485,
            note="good for German and English, recommended",
        ),
        LocalModelSpec(
            name="medium",
            repo="Systran/faster-whisper-medium",
            size_mb=1530,
            note="better, needs a strong CPU",
        ),
        LocalModelSpec(
            name="large-v3-turbo",
            repo="mobiuslabsgmbh/faster-whisper-large-v3-turbo",
            size_mb=1620,
            note="best, slow without many cores",
        ),
    )

    def __init__(self, directory: Path, fetch: Callable[[str, Path], None] = _from_hub) -> None:
        self._dir = Path(directory)
        self._fetch = fetch
        # Downloads land here first: the hub's partial files and renames fail on a
        # network share or a host mount as the data dir, a local temp dir is safe.
        self._staging = Path(tempfile.gettempdir()) / "aios-models"
        self._downloads: dict[str, asyncio.Task] = {}
        self._errors: dict[str, str] = {}

    def spec(self, name: str) -> LocalModelSpec:
        for spec in self.CATALOG:
            if spec.name == name:
                return spec
        raise LocalModelError(f"there is no local model {name!r}")

    def path_of(self, name: str) -> Path:
        return self._dir / self.spec(name).name

    def is_ready(self, name: str) -> bool:
        try:
            return (self.path_of(name) / READY).is_file()
        except LocalModelError:
            return False

    def states(self) -> list[LocalModelState]:
        return [self.state(spec.name) for spec in self.CATALOG]

    def state(self, name: str) -> LocalModelState:
        spec = self.spec(name)
        state = LocalModelState(
            name=spec.name, size_mb=spec.size_mb, note=spec.note, state="missing"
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

    def download(self, name: str) -> LocalModelState:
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

    def delete(self, name: str) -> LocalModelState:
        if name in self._downloads:
            raise LocalModelError(f"{name} is still downloading")
        shutil.rmtree(self.path_of(name), ignore_errors=True)
        self._errors.pop(name, None)
        log.info("local transcription model %s deleted", name)
        return self.state(name)

    async def _download(self, spec: LocalModelSpec) -> None:
        target = self.path_of(spec.name)
        staging = self._staging / spec.name
        log.info("downloading local transcription model %s from %s", spec.name, spec.repo)
        try:
            shutil.rmtree(staging, ignore_errors=True)
            shutil.rmtree(target, ignore_errors=True)
            staging.mkdir(parents=True)
            await asyncio.to_thread(self._fetch, spec.repo, staging)
            if not (staging / "model.bin").is_file():
                raise LocalModelError("the download has no model.bin")
            await asyncio.to_thread(self._move, staging, target)
            (target / READY).touch()
            log.info("local transcription model %s ready", spec.name)
        except Exception as exc:  # noqa: BLE001 - any failure is shown on the settings page
            log.warning("downloading local transcription model %s failed: %s", spec.name, exc)
            self._errors[spec.name] = str(exc) or type(exc).__name__
            shutil.rmtree(target, ignore_errors=True)
        finally:
            shutil.rmtree(staging, ignore_errors=True)
            self._downloads.pop(spec.name, None)

    @staticmethod
    def _move(staging: Path, target: Path) -> None:
        """The model's files, without the hub's bookkeeping, into the data dir."""
        target.mkdir(parents=True, exist_ok=True)
        for file in staging.iterdir():
            if file.is_file():
                shutil.copyfile(file, target / file.name)

    @staticmethod
    def _megabytes(path: Path) -> int:
        if not path.is_dir():
            return 0
        total = sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
        return total // 1_000_000

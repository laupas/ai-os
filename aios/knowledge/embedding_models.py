import asyncio
import logging
import os
import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path

from aios.knowledge.embedding_model_spec import EmbeddingModelSpec
from aios.transcription.local_model_error import LocalModelError
from aios.transcription.local_model_state import LocalModelState

log = logging.getLogger(__name__)

READY = ".ready"
MODEL = "model.onnx"
TOKENIZER = "tokenizer.json"


def _from_hub(repo: str, path: str, target: Path) -> Path:
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    from huggingface_hub import hf_hub_download

    return Path(hf_hub_download(repo, path, local_dir=target))


class EmbeddingModels:
    """The embedding models for local knowledge search, in the data dir: never part
    of the image, downloaded and deleted by an administrator (Settings → Knowledge).
    A model counts only once its download finished; a failed one is removed again."""

    CATALOG = (
        EmbeddingModelSpec(
            name="multilingual-e5-small",
            repo="Xenova/multilingual-e5-small",
            onnx_file="onnx/model_quantized.onnx",
            size_mb=120,
            note="about 100 languages, quick, recommended",
            licence="MIT",
            dimensions=384,
            pooling="mean",
            query_prefix="query: ",
            passage_prefix="passage: ",
        ),
        EmbeddingModelSpec(
            name="multilingual-e5-base",
            repo="Xenova/multilingual-e5-base",
            onnx_file="onnx/model_quantized.onnx",
            size_mb=280,
            note="about 100 languages, better, slower",
            licence="MIT",
            dimensions=768,
            pooling="mean",
            query_prefix="query: ",
            passage_prefix="passage: ",
        ),
        EmbeddingModelSpec(
            name="bge-small-en-v1.5",
            repo="Xenova/bge-small-en-v1.5",
            onnx_file="onnx/model_quantized.onnx",
            size_mb=35,
            note="English only, quickest",
            licence="MIT",
            dimensions=384,
            pooling="cls",
            query_prefix="Represent this sentence for searching relevant passages: ",
        ),
        EmbeddingModelSpec(
            name="bge-m3",
            repo="Xenova/bge-m3",
            onnx_file="onnx/model_quantized.onnx",
            size_mb=570,
            note="many languages, best, needs a strong CPU",
            licence="MIT",
            dimensions=1024,
            pooling="cls",
        ),
    )

    def __init__(
        self, directory: Path, fetch: Callable[[str, str, Path], Path] = _from_hub
    ) -> None:
        self._dir = Path(directory)
        self._fetch = fetch
        # Downloads land here first: the hub's partial files and renames fail on a
        # network share or a host mount as the data dir, a local temp dir is safe.
        self._staging = Path(tempfile.gettempdir()) / "aios-embedding-models"
        self._downloads: dict[str, asyncio.Task] = {}
        self._errors: dict[str, str] = {}

    def spec(self, name: str) -> EmbeddingModelSpec:
        for spec in self.CATALOG:
            if spec.name == name:
                return spec
        raise LocalModelError(f"there is no embedding model {name!r}")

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
            name=spec.name,
            size_mb=spec.size_mb,
            note=f"{spec.note} ({spec.licence})",
            state="missing",
        )
        if name in self._downloads:
            state.state = "downloading"
            state.downloaded_mb = self._megabytes(self._staging / spec.name)
        elif self.is_ready(name):
            state.state = "ready"
            state.downloaded_mb = self._megabytes(self.path_of(spec.name))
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
        log.info("embedding model %s deleted", name)
        return self.state(name)

    async def _download(self, spec: EmbeddingModelSpec) -> None:
        target = self.path_of(spec.name)
        staging = self._staging / spec.name
        log.info("downloading embedding model %s from %s", spec.name, spec.repo)
        try:
            shutil.rmtree(staging, ignore_errors=True)
            shutil.rmtree(target, ignore_errors=True)
            staging.mkdir(parents=True)
            model = await asyncio.to_thread(self._fetch, spec.repo, spec.onnx_file, staging)
            tokenizer = await asyncio.to_thread(self._fetch, spec.repo, TOKENIZER, staging)
            await asyncio.to_thread(self._move, {model: MODEL, tokenizer: TOKENIZER}, target)
            (target / READY).touch()
            log.info("embedding model %s ready", spec.name)
        except Exception as exc:  # noqa: BLE001 - any failure is shown on the settings page
            log.warning("downloading embedding model %s failed: %s", spec.name, exc)
            self._errors[spec.name] = str(exc) or type(exc).__name__
            shutil.rmtree(target, ignore_errors=True)
        finally:
            shutil.rmtree(staging, ignore_errors=True)
            self._downloads.pop(spec.name, None)

    @staticmethod
    def _move(files: dict[Path, str], target: Path) -> None:
        target.mkdir(parents=True, exist_ok=True)
        for source, name in files.items():
            if not source.is_file():
                raise LocalModelError(f"the download has no {name}")
            shutil.copyfile(source, target / name)

    @staticmethod
    def _megabytes(path: Path) -> int:
        if not path.is_dir():
            return 0
        total = sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
        return total // 1_000_000

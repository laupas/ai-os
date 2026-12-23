import threading
from pathlib import Path

from wasmtime import Config, Engine, Module


class WasiPython:
    """The Python interpreter built for WebAssembly (WASI) that `PythonSandbox`
    runs, and the pure-Python packages beside it, installed in the image under
    `root`: `python.wasm`, its standard library in `lib/` and packages in `site/`.

    Compiling `python.wasm` takes seconds, so it is done once, on first use, and
    kept as compiled code each run loads into an engine of its own."""

    def __init__(self, root: Path) -> None:
        self._root = root
        self._compiled: bytes | None = None
        self._lock = threading.Lock()

    @property
    def available(self) -> bool:
        return (self._root / "python.wasm").is_file() and self.lib.is_dir()

    @property
    def lib(self) -> Path:
        return self._root / "lib"

    @property
    def site(self) -> Path:
        return self._root / "site"

    @staticmethod
    def config() -> Config:
        """How every engine running it is set up; compiled code only loads into an
        engine set up the same way."""
        config = Config()
        config.epoch_interruption = True
        return config

    def module(self, engine: Engine) -> Module:
        with self._lock:
            if self._compiled is None:
                compiled = Module.from_file(Engine(self.config()), str(self._root / "python.wasm"))
                self._compiled = compiled.serialize()
        return Module.deserialize(engine, self._compiled)

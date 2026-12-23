import os
import stat
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path

from wasmtime import Engine, ExitTrap, Linker, Store, Trap, WasiConfig, WasmtimeError

from aios.config.python_config import PythonConfig
from aios.sandbox.python_run import PythonRun
from aios.sandbox.wasi_python import WasiPython

GUEST = Path(__file__).parent / "guest"
"""ai-os's own start-up code for the sandbox's Python (`sitecustomize.py`)."""
WATCH_SECONDS = 0.2
MAX_ENTRIES = 10_000
"""Files and folders a script may leave in `/out` and `/tmp` together."""


class PythonSandbox:
    """Runs a Python script an agent wrote in WebAssembly (`WasiPython`, run by
    wasmtime), never as a process of its own.

    The script sees nothing of ai-os: no environment variable but a few of its own,
    no file outside the folders handed to it, no network (WASI has none), no way to
    start a program. It reads its inputs in `/in` and writes what it hands back to
    `/out`; `/tmp` is its scratch space. The standard library, the packages and the
    inputs are read-only. Each run gets an engine of its own, its own folders
    (removed afterwards), a memory limit, and is stopped when it runs too long or
    writes too much (`PythonConfig`). At most `runs` run at once; the rest wait."""

    MAX_OUTPUT = 64_000
    """What is kept of what a script prints, per stream, in bytes."""
    MAX_FILES = 20

    def __init__(self, runtime: WasiPython, config: Callable[[], PythonConfig]) -> None:
        self._runtime = runtime
        self._config = config
        self._running = 0
        self._places = threading.Condition()

    @property
    def available(self) -> bool:
        return self._runtime.available

    def run(self, script: str, inputs: dict[str, bytes]) -> PythonRun:
        """Runs `script` with `inputs` as files in `/in`; blocks, so call it from a
        thread. Names in `inputs` are plain file names, checked by the caller."""
        with self._places:
            self._places.wait_for(lambda: self._running < self._config().runs)
            self._running += 1
        try:
            with tempfile.TemporaryDirectory(prefix="aios-python-") as work:
                return self._run(Path(work), script, inputs, self._config())
        finally:
            with self._places:
                self._running -= 1
                self._places.notify()

    def _run(
        self, work: Path, script: str, inputs: dict[str, bytes], limits: PythonConfig
    ) -> PythonRun:
        job, given, out, tmp = (work / d for d in ("job", "in", "out", "tmp"))
        for folder in (job, given, out, tmp):
            folder.mkdir()
        (job / "main.py").write_text(script, encoding="utf-8")
        for name, data in inputs.items():
            (given / name).write_bytes(data)
        stdout, stderr = bytearray(), bytearray()
        engine = Engine(WasiPython.config())
        module = self._runtime.module(engine)
        wasi = WasiConfig()
        wasi.argv = ["python", "/job/main.py"]
        wasi.env = [
            ("PYTHONPATH", "/aios:/site"),
            ("PYTHONDONTWRITEBYTECODE", "1"),
            ("PYTHONUTF8", "1"),
            ("HOME", "/tmp"),
            ("TMPDIR", "/tmp"),
        ]
        wasi.stdout_custom = self._capture(stdout)
        wasi.stderr_custom = self._capture(stderr)
        for host, guest, writable in (
            (self._runtime.lib, "/lib", False),
            (self._runtime.site, "/site", False),
            (GUEST, "/aios", False),
            (job, "/job", False),
            (given, "/in", False),
            (out, "/out", True),
            (tmp, "/tmp", True),
        ):
            if host.is_dir():
                wasi.preopen_dir(str(host), guest, writable)
        store = Store(engine)
        store.set_wasi(wasi)
        store.set_limits(memory_size=limits.memory_mb * 1024**2)
        store.set_epoch_deadline(1)
        linker = Linker(engine)
        linker.define_wasi()
        done = threading.Event()
        stopped: list[str] = []
        watcher = threading.Thread(
            target=self._watch, args=(engine, (out, tmp), limits, done, stopped), daemon=True
        )
        watcher.start()
        exit_code: int | None = None
        try:
            instance = linker.instantiate(store, module)
            instance.exports(store)["_start"](store)  # type: ignore[operator]
            exit_code = 0
        except ExitTrap as exc:
            exit_code = exc.code
        except (Trap, WasmtimeError) as exc:
            if not stopped:
                stderr.extend(
                    f"\n[sandbox] the script crashed: {str(exc).splitlines()[0]}".encode()
                )
        finally:
            done.set()
            watcher.join()
        return PythonRun(
            exit_code=None if stopped else exit_code,
            stdout=stdout.decode("utf-8", errors="replace"),
            stderr=stderr.decode("utf-8", errors="replace"),
            stopped=stopped[0] if stopped else None,
            files={} if stopped and stopped[0] == "disk" else self._files(out),
        )

    @classmethod
    def _capture(cls, into: bytearray) -> Callable[[bytes], None]:
        def write(data: bytes) -> None:
            room = cls.MAX_OUTPUT - len(into)
            if room > 0:
                into.extend(data[:room])

        return write

    @staticmethod
    def _watch(
        engine: Engine,
        folders: tuple[Path, ...],
        limits: PythonConfig,
        done: threading.Event,
        stopped: list[str],
    ) -> None:
        """Stops the run (an epoch past its deadline) when it runs past its time or
        writes more than it may."""
        ends = time.monotonic() + limits.seconds
        budget = limits.disk_mb * 1024**2
        while not done.wait(WATCH_SECONDS):
            if time.monotonic() > ends:
                stopped.append("time")
            elif PythonSandbox._written(folders) > budget:
                stopped.append("disk")
            else:
                continue
            engine.increment_epoch()
            return

    @staticmethod
    def _written(folders: tuple[Path, ...]) -> int:
        """Bytes under `folders`; past `MAX_ENTRIES` entries, more than any budget."""
        total, entries = 0, 0
        pending = list(folders)
        while pending:
            try:
                scan = os.scandir(pending.pop())
            except OSError:
                continue
            with scan:
                for entry in scan:
                    entries += 1
                    if entries > MAX_ENTRIES:
                        return 1 << 62
                    info = entry.stat(follow_symlinks=False)
                    if stat.S_ISDIR(info.st_mode):
                        pending.append(Path(entry.path))
                    else:
                        total += info.st_size
        return total

    @classmethod
    def _files(cls, out: Path) -> dict[str, bytes]:
        """The regular files at the top of `/out`, never a link or a folder."""
        files: dict[str, bytes] = {}
        for entry in sorted(os.scandir(out), key=lambda e: e.name):
            if len(files) >= cls.MAX_FILES:
                break
            if stat.S_ISREG(entry.stat(follow_symlinks=False).st_mode):
                files[entry.name] = Path(entry.path).read_bytes()
        return files

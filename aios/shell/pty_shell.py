import asyncio
import contextlib
import fcntl
import os
import signal
import struct
import termios

READ_SIZE = 64 * 1024
BACKLOG = 64
"""Chunks read ahead of the console; past that the terminal waits for the browser,
so a program printing without end does not fill ai-os's memory."""
GRACE = 2.0


class PtyShell:
    """One program in a pseudo terminal: what it prints comes from `read`, keys go
    in with `write`. Its own session and process group, so `close` ends it and
    whatever it started. Made by `ShellLauncher`."""

    def __init__(self, process: asyncio.subprocess.Process, master: int) -> None:
        self._process = process
        self._master = master
        self._loop = asyncio.get_running_loop()
        self._output: asyncio.Queue[bytes | None] = asyncio.Queue()
        self._paused = False
        self._ended = False
        self._loop.add_reader(master, self._readable)

    @classmethod
    async def start(
        cls, command: list[str], env: dict[str, str], cwd: str, cols: int, rows: int
    ) -> "PtyShell":
        master, slave = os.openpty()
        try:
            cls._set_size(master, cols, rows)
            process = await asyncio.create_subprocess_exec(
                *command,
                stdin=slave,
                stdout=slave,
                stderr=slave,
                env=env,
                cwd=cwd,
                start_new_session=True,
                # After setsid: the terminal becomes the session's, so job control
                # and Ctrl-C reach the program in front.
                preexec_fn=lambda: fcntl.ioctl(0, termios.TIOCSCTTY, 0),
            )
        except BaseException:
            os.close(master)
            raise
        finally:
            os.close(slave)
        os.set_blocking(master, False)
        return cls(process, master)

    @property
    def pid(self) -> int:
        return self._process.pid

    async def read(self) -> bytes | None:
        """The next output, or None once the program has ended."""
        chunk = await self._output.get()
        if self._paused and self._output.qsize() < BACKLOG // 2 and not self._ended:
            self._paused = False
            self._loop.add_reader(self._master, self._readable)
        return chunk

    def write(self, data: bytes) -> None:
        if self._ended:
            return
        view = memoryview(data)
        while view:
            try:
                written = os.write(self._master, view)
            except BlockingIOError:
                # The program does not read; dropping keys beats blocking ai-os.
                return
            except OSError:
                return
            view = view[written:]

    def resize(self, cols: int, rows: int) -> None:
        if not self._ended:
            with contextlib.suppress(OSError):
                self._set_size(self._master, cols, rows)

    async def close(self) -> None:
        """Hang up, as a closed terminal does; kill whatever is still there after
        a moment."""
        self._stop_reading()
        if self._process.returncode is None:
            self._signal(signal.SIGHUP)
            try:
                await asyncio.wait_for(self._process.wait(), GRACE)
            except TimeoutError:
                self._signal(signal.SIGKILL)
                await self._process.wait()
        with contextlib.suppress(OSError):
            os.close(self._master)

    def _readable(self) -> None:
        try:
            chunk = os.read(self._master, READ_SIZE)
        except BlockingIOError:
            return
        except OSError:
            chunk = b""  # EIO: the program and all it started are gone
        if not chunk:
            self._stop_reading()
            return
        self._output.put_nowait(chunk)
        if self._output.qsize() >= BACKLOG:
            self._paused = True
            self._loop.remove_reader(self._master)

    def _stop_reading(self) -> None:
        if self._ended:
            return
        self._ended = True
        if not self._paused:
            self._loop.remove_reader(self._master)
        self._output.put_nowait(None)

    def _signal(self, sig: signal.Signals) -> None:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(self._process.pid, sig)

    @staticmethod
    def _set_size(fd: int, cols: int, rows: int) -> None:
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

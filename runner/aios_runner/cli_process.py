import asyncio
import contextlib
import logging
import os
import shutil
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import claude_agent_sdk

log = logging.getLogger(__name__)

Send = Callable[[dict[str, Any]], Awaitable[None]]
# What a sandboxed run keeps of this process's environment: enough to run
# programs, nothing a login or a token could be in.
PLAIN_ENV = ("PATH", "HOME", "USER", "LOGNAME", "SHELL", "LANG", "LC_ALL", "TMPDIR", "TERM")
LINE_LIMIT = 64 * 1024 * 1024


class CliProcess:
    """One run: the Claude CLI started with the arguments ai-os sent, its stdin fed
    from ai-os, and every line it prints sent back. The CLI is the one the Claude
    Agent SDK brings, of the version ai-os pinned when this was installed."""

    STOP_GRACE = 5.0

    def __init__(self, run_id: str, send: Send) -> None:
        self._run_id = run_id
        self._send = send
        self._process: asyncio.subprocess.Process | None = None
        self._stderr: list[str] = []
        # What ai-os writes while the CLI is still starting; sent once it runs.
        self._pending: list[str] = []
        self._ended = False
        self._stopped = False

    @staticmethod
    def cli() -> str:
        bundled = Path(claude_agent_sdk.__file__).parent / "_bundled" / "claude"
        if bundled.is_file():
            return str(bundled)
        found = shutil.which("claude")
        if found is None:
            raise FileNotFoundError("no Claude CLI: reinstall aios-runner")
        return found

    @staticmethod
    def config_dir() -> Path:
        """Where the CLI keeps its state here, sessions included (`CLAUDE_CONFIG_DIR`)."""
        config = Path.home() / ".aios-runner" / "claude"
        config.mkdir(mode=0o700, parents=True, exist_ok=True)
        return config

    @staticmethod
    def environment(sandboxed: bool, extra: dict[str, str]) -> dict[str, str]:
        if sandboxed:
            base = {k: v for k, v in os.environ.items() if k in PLAIN_ENV}
        else:
            base = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        config = CliProcess.config_dir()
        return {**base, **extra, "CLAUDE_CONFIG_DIR": str(config)}

    async def start(self, args: list[str], env: dict[str, str], cwd: Path) -> None:
        process = await asyncio.create_subprocess_exec(
            self.cli(),
            *args,
            cwd=str(cwd),
            env={**env, "PWD": str(cwd)},
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            limit=LINE_LIMIT,
        )
        assert process.stdin is not None
        # No await from here until it is set: whatever arrived meanwhile goes first.
        for data in self._pending:
            process.stdin.write(data.encode())
        self._pending.clear()
        self._process = process
        if self._stopped:
            await self.stop()
            return
        await process.stdin.drain()
        if self._ended:
            self.end_input()

    async def pump(self) -> int:
        """Sends the CLI's lines until it ends; its exit code."""
        process = self._process
        if process is None:
            return -1
        assert process.stdout is not None
        stderr = asyncio.create_task(self._read_stderr())
        while line := await process.stdout.readline():
            await self._send({"type": "stdout", "run": self._run_id, "line": line.decode()})
        code = await process.wait()
        with contextlib.suppress(Exception):
            await asyncio.wait_for(stderr, 2)
        return code

    def stderr_tail(self) -> str:
        return "".join(self._stderr)[-4000:]

    async def _read_stderr(self) -> None:
        process = self._process
        assert process is not None and process.stderr is not None
        while line := await process.stderr.readline():
            text = line.decode(errors="replace")
            log.debug("cli %s: %s", self._run_id[:8], text.rstrip())
            self._stderr.append(text)
            if len(self._stderr) > 200:
                del self._stderr[:100]

    async def write(self, data: str) -> None:
        if self._process is None:
            self._pending.append(data)
            return
        if self._process and self._process.stdin and not self._process.stdin.is_closing():
            self._process.stdin.write(data.encode())
            await self._process.stdin.drain()

    def end_input(self) -> None:
        self._ended = True
        if self._process and self._process.stdin and not self._process.stdin.is_closing():
            self._process.stdin.close()

    async def stop(self) -> None:
        self._stopped = True
        process = self._process
        if process is None or process.returncode is not None:
            return
        self.end_input()
        with contextlib.suppress(ProcessLookupError):
            process.terminate()
        try:
            await asyncio.wait_for(process.wait(), self.STOP_GRACE)
        except TimeoutError:
            with contextlib.suppress(ProcessLookupError):
                process.kill()

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from contextlib import suppress
from typing import Any

from claude_agent_sdk import CLIConnectionError, ProcessError
from claude_agent_sdk._internal.transport import Transport

from aios.runners.runner_link import RunnerLink

log = logging.getLogger(__name__)


class RemoteCliTransport(Transport):
    """The SDK's transport to a Claude CLI running on a runner: what the SDK
    writes goes to the CLI's stdin there, and the lines it prints come back.

    `start` is what the runner needs to start it (arguments, environment, sealed
    credentials, skills); this class adds only the run's id.
    """

    STOP_TIMEOUT = 5.0

    def __init__(
        self, link: RunnerLink, run_id: str, start: dict[str, Any], max_buffer_size: int
    ) -> None:
        self._link = link
        self._run_id = run_id
        self._start = start
        self._max = max_buffer_size
        self._queue: asyncio.Queue[dict[str, Any]] | None = None
        self._ready = False
        self._exited = False

    async def connect(self) -> None:
        self._queue = self._link.open_run(self._run_id)
        try:
            await self._link.send({**self._start, "type": "start", "run": self._run_id})
        except Exception as exc:
            self._link.close_run(self._run_id)
            raise CLIConnectionError(f"could not start the run on the runner: {exc}") from exc
        self._ready = True

    async def write(self, data: str) -> None:
        if not self._ready:
            raise CLIConnectionError("the run on the runner is not ready for writing")
        try:
            await self._link.send({"type": "stdin", "run": self._run_id, "data": data})
        except Exception as exc:
            self._ready = False
            raise CLIConnectionError(f"lost the runner: {exc}") from exc

    async def end_input(self) -> None:
        if self._ready:
            with suppress(Exception):
                await self._link.send({"type": "end_input", "run": self._run_id})

    def read_messages(self) -> AsyncIterator[dict[str, Any]]:
        return self._read()

    async def _read(self) -> AsyncIterator[dict[str, Any]]:
        if self._queue is None:
            raise CLIConnectionError("Not connected")
        while True:
            message = await self._queue.get()
            if message.get("type") == "exit":
                self._exited = True
                self._ready = False
                code = int(message.get("code") or 0)
                if code != 0:
                    detail = str(message.get("error") or "")[-2000:]
                    raise ProcessError(
                        f"the CLI on the runner failed with exit code {code}",
                        exit_code=code,
                        stderr=detail or "see the runner's log",
                    )
                return
            line = str(message.get("line", "")).strip()
            if len(line) > self._max:
                raise CLIConnectionError(f"a message over {self._max} bytes from the runner")
            if not line.startswith("{"):
                continue
            yield json.loads(line)

    async def close(self) -> None:
        self._ready = False
        try:
            if not self._exited and not self._link.closed:
                with suppress(Exception):
                    await asyncio.wait_for(
                        self._link.send({"type": "stop", "run": self._run_id}),
                        self.STOP_TIMEOUT,
                    )
        finally:
            self._link.close_run(self._run_id)

    def is_ready(self) -> bool:
        return self._ready

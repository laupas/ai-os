import asyncio
import contextlib
import logging
import os
import platform
from typing import Any

import aiohttp

from aios_runner import __version__
from aios_runner.cli_process import CliProcess
from aios_runner.credential_opener import CredentialOpener
from aios_runner.runner_config import RunnerConfig
from aios_runner.sandbox_check import SandboxCheck
from aios_runner.session_store import SessionStore
from aios_runner.workspace import Workspace

log = logging.getLogger(__name__)

MAX_MESSAGE = 64 * 1024 * 1024
SANDBOXED = {"sandbox", "files"}
FEATURES = ["sessions"]
"""What this client does beyond the first protocol: `sessions` takes a session's
transcript along at the start of a run and gives it back when asked."""


class RunnerClient:
    """Keeps the connection to ai-os and runs what it starts.

    It connects out (no open port needed), says hello, and then does what ai-os
    asks: start a CLI, feed its stdin, stop it, resolve paths. A lost connection
    stops every run, since ai-os has given them up, and is tried again with a
    growing pause.
    """

    def __init__(self, config: RunnerConfig) -> None:
        self._config = config
        self._opener = CredentialOpener(config.private_key)
        self._workspace = Workspace()
        self._runs: dict[str, CliProcess] = {}
        self._tasks: set[asyncio.Task[Any]] = set()
        self._lock = asyncio.Lock()
        self._ws: aiohttp.ClientWebSocketResponse | None = None

    async def run_forever(self) -> None:
        pause = 1.0
        while True:
            try:
                await self._connect()
                pause = 1.0
            except aiohttp.WSServerHandshakeError as exc:
                if exc.status in {401, 403, 404}:
                    log.error("ai-os does not know this runner (removed, or joined again)")
                    pause = 60.0
                else:
                    log.warning("could not connect: %s", exc)
            except (aiohttp.ClientError, OSError) as exc:
                log.warning("connection to ai-os lost: %s", exc)
            finally:
                await self._stop_all()
            await asyncio.sleep(pause)
            pause = min(pause * 2, 60.0)

    async def _connect(self) -> None:
        url = self._config.url.rstrip("/").replace("http", "ws", 1) + "/hooks/runner/connect"
        headers = {"Authorization": f"Bearer {self._config.secret}"}
        async with (
            aiohttp.ClientSession() as session,
            session.ws_connect(url, headers=headers, heartbeat=30, max_msg_size=MAX_MESSAGE) as ws,
        ):
            self._ws = ws
            await self._send(
                {
                    "type": "hello",
                    "version": __version__,
                    "platform": f"{platform.system()} {platform.machine()}",
                    "sandbox": SandboxCheck.available(),
                    "work_root": self._workspace.root,
                    "features": FEATURES,
                }
            )
            log.info("connected to %s as %s", self._config.url, self._config.runner)
            async for message in ws:
                if message.type == aiohttp.WSMsgType.TEXT:
                    await self._handle(message.json())
                elif message.type in {aiohttp.WSMsgType.ERROR, aiohttp.WSMsgType.CLOSED}:
                    break
            self._ws = None

    async def _send(self, message: dict[str, Any]) -> None:
        ws = self._ws
        if ws is None or ws.closed:
            return
        async with self._lock:
            await ws.send_json(message)

    async def _handle(self, message: dict[str, Any]) -> None:
        kind = message.get("type")
        run = self._runs.get(str(message.get("run")))
        if kind == "start":
            run_id = str(message.get("run"))
            process = CliProcess(run_id, self._send)
            self._runs[run_id] = process
            self._spawn(self._start(message, process))
        elif kind == "stdin" and run is not None:
            await run.write(str(message.get("data", "")))
        elif kind == "end_input" and run is not None:
            run.end_input()
        elif kind == "stop" and run is not None:
            self._spawn(run.stop())
        elif kind == "resolve":
            await self._resolve(message)
        elif kind == "session":
            await self._session(message)

    async def _resolve(self, message: dict[str, Any]) -> None:
        try:
            paths = [os.path.realpath(str(p)) for p in message.get("paths", [])]
            answer: dict[str, Any] = {"paths": paths}
        except Exception as exc:
            answer = {"error": str(exc)}
        await self._send({"type": "answer", "id": message.get("id"), **answer})

    async def _session(self, message: dict[str, Any]) -> None:
        """Gives back a session's transcript as the last run left it."""
        try:
            folder = self._workspace.folder(str(message.get("key")))
            store = SessionStore(CliProcess.config_dir(), folder)
            answer: dict[str, Any] = {"files": store.get(str(message.get("session")))}
        except Exception as exc:
            answer = {"error": str(exc)}
        await self._send({"type": "answer", "id": message.get("id"), **answer})

    async def _start(self, message: dict[str, Any], process: CliProcess) -> None:
        run_id = str(message["run"])
        access = str(message.get("access", "sandbox"))
        code, error = -1, ""
        folder = None
        try:
            folder = self._workspace.folder(str(message["key"]))
            Workspace.write_skills(folder, dict(message.get("skills") or {}))
            if isinstance(session := message.get("session"), dict):
                SessionStore(CliProcess.config_dir(), folder).put(
                    str(session.get("id")), session.get("files")
                )
            secrets = self._opener.open(str(message["sealed"])) if message.get("sealed") else {}
            env = CliProcess.environment(
                access in SANDBOXED, {**dict(message.get("env") or {}), **secrets}
            )
            log.info("run %s: %s access in %s", run_id[:8], access, folder)
            await process.start([str(a) for a in message.get("args", [])], env, folder)
            code = await process.pump()
            error = process.stderr_tail() if code else ""
        except Exception as exc:
            log.exception("run %s failed", run_id[:8])
            error = str(exc)
        finally:
            self._runs.pop(run_id, None)
            if folder is not None and access == "sandbox":
                Workspace.clear(folder)
            with contextlib.suppress(Exception):
                await self._send({"type": "exit", "run": run_id, "code": code, "error": error})
            log.info("run %s ended (%s)", run_id[:8], code)

    def _spawn(self, coroutine: Any) -> None:
        task = asyncio.get_running_loop().create_task(coroutine)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _stop_all(self) -> None:
        runs = list(self._runs.values())
        await asyncio.gather(*(r.stop() for r in runs), return_exceptions=True)

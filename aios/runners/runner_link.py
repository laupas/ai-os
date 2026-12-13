import asyncio
import itertools
import logging
import posixpath
import re
from collections.abc import Awaitable, Callable
from typing import Any

log = logging.getLogger(__name__)

Send = Callable[[dict[str, Any]], Awaitable[None]]
Close = Callable[[], Awaitable[Any]]
KEY = re.compile(r"[^A-Za-z0-9_.-]")


class RunnerLink:
    """One connected runner: sends it messages and routes what it answers to the
    run or the question waiting for it.

    A run receives the lines its CLI writes and, at the end, `{"type": "exit"}`.
    When the connection drops, every open run ends with an exit and every open
    question fails, so nothing waits for a computer that is gone.
    """

    RESOLVE_TIMEOUT = 15.0
    SESSION_TIMEOUT = 60.0

    def __init__(
        self, runner_id: str, send: Send, hello: dict[str, Any], close: Close | None = None
    ) -> None:
        self.runner_id = runner_id
        self._send = send
        self._close = close
        self._closing: set[asyncio.Task[Any]] = set()
        self.version = str(hello.get("version", ""))
        self.platform = str(hello.get("platform", ""))
        self.sandbox = bool(hello.get("sandbox", False))
        self.work_root = str(hello.get("work_root", ""))
        features = hello.get("features")
        self.sessions = isinstance(features, list) and "sessions" in features
        """It takes a session's transcript along and gives it back (runner 2.1.0 on)."""
        self._runs: dict[str, asyncio.Queue[dict[str, Any]]] = {}
        self._reserved: set[str] = set()
        self._questions: dict[str, asyncio.Future[dict[str, Any]]] = {}
        self._ids = itertools.count(1)
        self._closed = False

    @property
    def active(self) -> int:
        """Runs going on, and those a turn has taken a place for but not opened yet."""
        return len(self._reserved | set(self._runs))

    def reserve(self, run_id: str) -> None:
        """Takes a place for a run as soon as it is chosen, so two turns choosing at
        once do not both take the last one."""
        self._reserved.add(run_id)

    def release(self, run_id: str) -> None:
        self._reserved.discard(run_id)

    @property
    def closed(self) -> bool:
        return self._closed

    @staticmethod
    def key_of(conversation_id: str, agent: str) -> str:
        return KEY.sub("_", f"{conversation_id}-{agent}")[:120]

    def workdir(self, key: str) -> str:
        """The run's folder on the runner; the runner works it out the same way."""
        return posixpath.join(self.work_root, key)

    async def send(self, message: dict[str, Any]) -> None:
        if self._closed:
            raise ConnectionError(f"the runner {self.runner_id} is not connected")
        await self._send(message)

    def open_run(self, run_id: str) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._runs[run_id] = queue
        return queue

    def close_run(self, run_id: str) -> None:
        self._runs.pop(run_id, None)

    async def resolve(self, run_id: str, paths: list[str]) -> list[str]:
        """The paths as the runner's filesystem resolves them."""
        answer = await self._ask({"type": "resolve", "run": run_id, "paths": paths})
        if answer.get("error"):
            raise ValueError(str(answer["error"]))
        resolved = answer.get("paths")
        if not isinstance(resolved, list) or len(resolved) != len(paths):
            raise ValueError("the runner answered no paths")
        return [str(p) for p in resolved]

    async def session(self, key: str, session_id: str) -> dict[str, str]:
        """The files of a session's transcript as the runner has them after a run."""
        answer = await self._ask(
            {"type": "session", "key": key, "session": session_id}, self.SESSION_TIMEOUT
        )
        if answer.get("error"):
            raise ValueError(str(answer["error"]))
        files = answer.get("files")
        if not isinstance(files, dict) or not files:
            raise ValueError("the runner has no transcript of the session")
        return {str(k): str(v) for k, v in files.items()}

    async def _ask(self, message: dict[str, Any], timeout: float | None = None) -> dict[str, Any]:
        question = str(next(self._ids))
        future: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
        self._questions[question] = future
        try:
            await self.send({**message, "id": question})
            return await asyncio.wait_for(future, timeout or self.RESOLVE_TIMEOUT)
        finally:
            self._questions.pop(question, None)

    def receive(self, message: dict[str, Any]) -> None:
        kind = message.get("type")
        if kind in {"stdout", "exit"}:
            queue = self._runs.get(str(message.get("run")))
            if queue is not None:
                queue.put_nowait(message)
            return
        if kind == "answer":
            future = self._questions.get(str(message.get("id")))
            if future is not None and not future.done():
                future.set_result(message)
            return
        log.debug("runner %s: ignored a %s message", self.runner_id, kind)

    def drop(self) -> None:
        self._closed = True
        for queue in self._runs.values():
            queue.put_nowait({"type": "exit", "code": -1, "error": "the runner disconnected"})
        for future in self._questions.values():
            if not future.done():
                future.set_exception(ConnectionError("the runner disconnected"))
        self._questions.clear()

    def shut(self) -> None:
        """Drops the link and closes the connection from this side."""
        self.drop()
        if self._close is not None:
            task = asyncio.get_running_loop().create_task(self._close())
            self._closing.add(task)
            task.add_done_callback(self._closing.discard)

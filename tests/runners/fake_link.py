from collections.abc import Callable
from typing import Any

from aios.runners.runner_link import RunnerLink


class FakeLink:
    """A runner link whose messages are kept, for tests without a WebSocket."""

    def __init__(
        self,
        runner_id: str = "mac",
        sandbox: bool = True,
        features: list[str] | None = None,
        answer: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    ) -> None:
        self.sent: list[dict[str, Any]] = []
        self._answer = answer
        self.link = RunnerLink(
            runner_id,
            self._send,
            {
                "version": "t",
                "platform": "Darwin arm64",
                "sandbox": sandbox,
                "work_root": "/tmp/w",
                "features": features or [],
            },
        )

    async def _send(self, message: dict[str, Any]) -> None:
        self.sent.append(message)
        if self._answer is not None and "id" in message:
            self.link.receive({"type": "answer", "id": message["id"], **self._answer(message)})

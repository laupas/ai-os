from typing import Any

from aios.runners.runner_link import RunnerLink


class FakeLink:
    """A runner link whose messages are kept, for tests without a WebSocket."""

    def __init__(self, runner_id: str = "mac", sandbox: bool = True) -> None:
        self.sent: list[dict[str, Any]] = []
        self.link = RunnerLink(
            runner_id,
            self._send,
            {"version": "t", "platform": "Darwin arm64", "sandbox": sandbox, "work_root": "/tmp/w"},
        )

    async def _send(self, message: dict[str, Any]) -> None:
        self.sent.append(message)

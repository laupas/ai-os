from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager

from aios.engine.host_run import HostRun
from aios.engine.turn_request import TurnRequest


class HostPlacement(ABC):
    """Decides where a turn's main agent runs: None for ai-os itself, else the
    runner it was placed on, held for the block. Raises when the agent wants a
    runner and none fits; `on_wait(why)` is called once if it waits for one."""

    @abstractmethod
    def placed(
        self, request: TurnRequest, on_wait: Callable[[str], Awaitable[None]] | None = None
    ) -> AbstractAsyncContextManager[HostRun | None]: ...

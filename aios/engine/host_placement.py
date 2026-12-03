from abc import ABC, abstractmethod

from aios.engine.host_run import HostRun
from aios.engine.turn_request import TurnRequest


class HostPlacement(ABC):
    """Decides where a turn's main agent runs: None for ai-os itself, else the
    runner it was placed on. Raises when the agent wants a runner and none fits."""

    @abstractmethod
    def place(self, request: TurnRequest) -> HostRun | None: ...

from abc import ABC, abstractmethod

from aios.entities.usage.turn_usage import TurnUsage


class UsageSink(ABC):
    """Where a turn's usage goes once it is known: the log, and whatever keeps a
    running total of it (budgets)."""

    @abstractmethod
    async def record(self, usage: TurnUsage) -> None: ...

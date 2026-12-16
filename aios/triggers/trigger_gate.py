from abc import ABC, abstractmethod

from aios.entities.triggers.trigger import Trigger
from aios.entities.users.user import User


class TriggerGate(ABC):
    """Whether a trigger's run may start now, asked before anything is opened. A
    run it holds back is recorded as skipped, with the reason."""

    @abstractmethod
    async def refusal(self, trigger: Trigger, user: User) -> str | None:
        """Why the run is skipped, or None to run it."""

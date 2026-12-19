from abc import ABC, abstractmethod
from datetime import datetime

from aios.entities.triggers.trigger import Trigger


class FollowUpSource(ABC):
    """Runs that are due without a trigger file: built for the moment and handed to
    the one trigger loop (`TriggerLoop`), so they run, are recorded and count against
    budgets exactly like a trigger's (a goal's follow-up, `GoalFollowUps`).

    The loop takes each due run before starting it and starts it only when `taken`
    says so; a source keeps what it was given persisted, so a run is started once
    per due time, also across ticks and restarts.
    """

    @abstractmethod
    async def due(self, now: datetime) -> list[Trigger]:
        """What is due now. Its ids must not be a trigger's name (use a prefix with
        a colon, which no name has)."""

    @abstractmethod
    async def taken(self, trigger: Trigger, now: datetime) -> bool:
        """Records that the run is being started; False when it should not run after
        all (no longer due, or held back for a reason the source recorded)."""

    @abstractmethod
    async def finished(self, trigger: Trigger) -> None:
        """Called after the run ended, however it ended."""

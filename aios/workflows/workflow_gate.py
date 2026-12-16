from abc import ABC, abstractmethod

from aios.entities.users.user import User


class WorkflowGate(ABC):
    """Whether a workflow run may start now. A run it holds back is kept as
    skipped, with the reason, and the start fails with it."""

    @abstractmethod
    async def refusal(self, user: User, trigger_id: str | None) -> str | None:
        """Why the run is skipped, or None to start it."""

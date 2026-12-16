from abc import ABC, abstractmethod

from aios.entities.users.user import User


class ServiceSpendCheck(ABC):
    """Whether a user may spend `usd` more on a paid service (a picture) now."""

    @abstractmethod
    async def refusal(self, user: User, usd: float) -> str | None:
        """Why not, for the agent; None if they may."""

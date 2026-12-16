from abc import ABC, abstractmethod


class SkillProposalNotifier(ABC):
    """Tells the people who look after ai-os that a proposal waits, or that one
    approved could not be applied."""

    @abstractmethod
    async def notify(self, text: str) -> None: ...

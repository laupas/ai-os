from abc import ABC, abstractmethod


class StoreUpdateNotifier(ABC):
    """Tells the people who look after ai-os what an update check found: the Store's, or
    the one for ai-os itself."""

    @abstractmethod
    async def notify(self, text: str) -> None: ...

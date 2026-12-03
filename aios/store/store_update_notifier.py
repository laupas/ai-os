from abc import ABC, abstractmethod


class StoreUpdateNotifier(ABC):
    """Tells the people who look after ai-os what the Store check found."""

    @abstractmethod
    async def notify(self, text: str) -> None: ...

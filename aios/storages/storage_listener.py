from abc import ABC, abstractmethod


class StorageListener(ABC):
    """Told after the files of a storage changed, e.g. to index them again."""

    @abstractmethod
    def changed(self, storage: str) -> None: ...

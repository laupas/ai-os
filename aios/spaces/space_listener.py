from abc import ABC, abstractmethod


class SpaceListener(ABC):
    """Told after the files of a space changed, e.g. to index them again."""

    @abstractmethod
    def changed(self, space: str) -> None: ...

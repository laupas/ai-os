from abc import ABC, abstractmethod


class HostPaths(ABC):
    """Resolves paths on the computer a turn runs on (symlinks, `..`), so a rule
    compares the place a tool would really reach, not what the agent wrote."""

    @abstractmethod
    async def resolve(self, paths: list[str]) -> list[str]: ...

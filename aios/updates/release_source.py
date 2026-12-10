from abc import ABC, abstractmethod

from aios.updates.latest_release import LatestRelease


class ReleaseSource(ABC):
    """Where the newest version of ai-os is read from."""

    @abstractmethod
    async def latest(self, repo: str) -> LatestRelease:
        """The newest version of `repo` (`owner/name`); raises ReleaseSourceError when it
        cannot be read."""

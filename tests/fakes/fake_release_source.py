from aios.updates.latest_release import LatestRelease
from aios.updates.release_source import ReleaseSource
from aios.updates.release_source_error import ReleaseSourceError


class FakeReleases(ReleaseSource):
    """A repository whose newest version a test sets; None: it cannot be read."""

    def __init__(self) -> None:
        self.release: LatestRelease | None = LatestRelease(version="2.4.0")
        self.asked: list[str] = []

    async def latest(self, repo: str) -> LatestRelease:
        self.asked.append(repo)
        if self.release is None:
            raise ReleaseSourceError("GitHub could not be reached")
        return self.release

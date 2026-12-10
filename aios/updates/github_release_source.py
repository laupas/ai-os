import tomllib

import aiohttp

from aios.updates.latest_release import LatestRelease
from aios.updates.release_source import ReleaseSource
from aios.updates.release_source_error import ReleaseSourceError

TIMEOUT = aiohttp.ClientTimeout(total=20)
API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"
HEADERS = {"User-Agent": "ai-os-update-check", "Accept": "application/vnd.github+json"}


class GitHubReleaseSource(ReleaseSource):
    """The newest GitHub release of the repository; a repository without releases
    counts with the version in `pyproject.toml` on its default branch. Public and
    unauthenticated: nothing about this installation is sent."""

    def __init__(self, api: str = API, raw: str = RAW) -> None:
        self._api = api.rstrip("/")
        self._raw = raw.rstrip("/")

    async def latest(self, repo: str) -> LatestRelease:
        try:
            async with aiohttp.ClientSession(timeout=TIMEOUT, headers=HEADERS) as session:
                release = await self._release(session, repo)
                return release or await self._pyproject(session, repo)
        except aiohttp.ClientError as exc:
            raise ReleaseSourceError(f"GitHub could not be reached: {exc}") from exc
        except TimeoutError as exc:
            raise ReleaseSourceError("GitHub did not answer in time") from exc

    async def _release(self, session: aiohttp.ClientSession, repo: str) -> LatestRelease | None:
        async with session.get(f"{self._api}/repos/{repo}/releases/latest") as response:
            if response.status == 404:  # no release yet, or no such repository
                return None
            if response.status != 200:
                raise ReleaseSourceError(f"GitHub answered {response.status} for {repo}'s releases")
            body = await response.json()
        version = str(body.get("tag_name") or "").removeprefix("v")
        if not version:
            return None
        notes = (body.get("body") or "").strip() or None
        return LatestRelease(version=version, notes=notes, url=body.get("html_url"))

    async def _pyproject(self, session: aiohttp.ClientSession, repo: str) -> LatestRelease:
        async with session.get(f"{self._raw}/{repo}/HEAD/pyproject.toml") as response:
            if response.status == 404:
                raise ReleaseSourceError(f"{repo} has neither a release nor a pyproject.toml")
            if response.status != 200:
                raise ReleaseSourceError(f"GitHub answered {response.status} for {repo}")
            text = await response.text()
        try:
            version = tomllib.loads(text)["project"]["version"]
        except (tomllib.TOMLDecodeError, KeyError, TypeError) as exc:
            raise ReleaseSourceError(f"{repo}'s pyproject.toml names no version") from exc
        return LatestRelease(version=str(version), url=f"https://github.com/{repo}/commits/HEAD")

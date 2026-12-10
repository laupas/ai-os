import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from aios.updates.github_release_source import GitHubReleaseSource
from aios.updates.release_source_error import ReleaseSourceError

PYPROJECT = '[project]\nname = "aios"\nversion = "2.5.0"\n'


async def _server(release: dict | None, pyproject: str | None) -> TestServer:
    async def latest(request: web.Request) -> web.Response:
        assert request.match_info["repo"] == "laupas/ai-os"
        return web.json_response(release) if release else web.Response(status=404)

    async def raw(request: web.Request) -> web.Response:
        return web.Response(text=pyproject) if pyproject else web.Response(status=404)

    app = web.Application()
    app.router.add_get("/api/repos/{repo:.+}/releases/latest", latest)
    app.router.add_get("/raw/laupas/ai-os/HEAD/pyproject.toml", raw)
    server = TestServer(app)
    await server.start_server()
    return server


def _source(server: TestServer) -> GitHubReleaseSource:
    base = str(server.make_url("")).rstrip("/")
    return GitHubReleaseSource(api=f"{base}/api", raw=f"{base}/raw")


async def test_the_newest_release_counts() -> None:
    release = {"tag_name": "v2.6.0", "body": " Notes ", "html_url": "https://r"}
    server = await _server(release, PYPROJECT)
    try:
        latest = await _source(server).latest("laupas/ai-os")
    finally:
        await server.close()
    assert latest.version == "2.6.0" and latest.notes == "Notes" and latest.url == "https://r"


async def test_without_releases_the_pyproject_version_counts() -> None:
    server = await _server(None, PYPROJECT)
    try:
        latest = await _source(server).latest("laupas/ai-os")
    finally:
        await server.close()
    assert latest.version == "2.5.0" and latest.notes is None


async def test_neither_is_an_error() -> None:
    server = await _server(None, None)
    try:
        with pytest.raises(ReleaseSourceError, match="neither a release nor a pyproject.toml"):
            await _source(server).latest("laupas/ai-os")
    finally:
        await server.close()

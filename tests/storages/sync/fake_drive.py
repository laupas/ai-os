import re

from aiohttp import web
from aiohttp.test_utils import TestServer

FOLDER_URL = "https://drive.google.com/drive/folders/top"
FOLDER = "application/vnd.google-apps.folder"


class FakeDrive:
    """The Drive API as a sync sees it: `files.list` of one folder's children, a
    file's bytes (`alt=media`) and a Google file's export. `items` are id to
    (parent, name, mimeType, content, version)."""

    def __init__(self) -> None:
        self.items: dict[str, tuple[str, str, str, bytes, str]] = {}
        self.exports: list[str] = []
        app = web.Application()
        app.router.add_get("/drive/v3/files", self._list)
        app.router.add_get("/drive/v3/files/{id}", self._media)
        app.router.add_get("/drive/v3/files/{id}/export", self._export)
        self.server = TestServer(app)

    @property
    def base(self) -> str:
        return str(self.server.make_url("/drive/v3"))

    async def _list(self, request: web.Request) -> web.Response:
        assert request.headers["Authorization"] == "Bearer good"
        assert request.query["supportsAllDrives"] == "true"
        found = re.match(r"'([^']+)' in parents", request.query["q"])
        assert found is not None
        rows = [
            {
                "id": item_id,
                "name": name,
                "mimeType": mime,
                **(
                    {}
                    if mime.startswith("application/vnd.google-apps")
                    else {"size": str(len(content)), "md5Checksum": version}
                ),
                "version": version,
                "webViewLink": f"https://drive.google.com/file/d/{item_id}/view",
            }
            for item_id, (parent, name, mime, content, version) in sorted(self.items.items())
            if parent == found.group(1)
        ]
        start = int(request.query.get("pageToken") or 0)
        body: dict = {"files": rows[start : start + 2]}
        if len(rows) > start + 2:
            body["nextPageToken"] = str(start + 2)
        return web.json_response(body)

    async def _media(self, request: web.Request) -> web.Response:
        assert request.query["alt"] == "media"
        return web.Response(body=self.items[request.match_info["id"]][3])

    async def _export(self, request: web.Request) -> web.Response:
        self.exports.append(request.query["mimeType"])
        return web.Response(body=b"exported " + request.query["mimeType"].encode())

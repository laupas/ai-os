import base64
from urllib.parse import quote, unquote

from aiohttp import web
from aiohttp.test_utils import TestServer

FOLDER_URL = "https://contoso.sharepoint.com/sites/QMS/Shared%20Documents/Current"


class FakeGraph:
    """Microsoft Graph as a sync sees it: a sharing link resolved to a folder, its
    children page by page (two per page), and each file's content behind a redirect
    to a download address that needs no token. `files` is path to (content, cTag);
    a file's id is its path. Only `tokens` are accepted."""

    def __init__(self) -> None:
        self.files: dict[str, tuple[bytes, str]] = {}
        self.tokens = {"good"}
        self.throttle: set[str] = set()
        self.foreign_next = False
        self.downloads: list[str] = []
        self.download_auth: list[str | None] = []
        app = web.Application()
        app.router.add_get("/v1.0/shares/{share}/driveItem", self._share)
        app.router.add_get("/v1.0/drives/d1/items/{item}/children", self._children)
        app.router.add_get("/v1.0/drives/d1/items/{item}/content", self._content)
        app.router.add_get("/download/{item}", self._download)
        self.server = TestServer(app)

    @property
    def base(self) -> str:
        return str(self.server.make_url("/v1.0"))

    def _check(self, request: web.Request) -> None:
        if request.headers.get("Authorization", "").removeprefix("Bearer ") not in self.tokens:
            raise web.HTTPUnauthorized()
        if request.path in self.throttle:
            self.throttle.discard(request.path)
            raise web.HTTPTooManyRequests(headers={"Retry-After": "0"})

    async def _share(self, request: web.Request) -> web.Response:
        self._check(request)
        share = request.match_info["share"].removeprefix("u!")
        url = base64.urlsafe_b64decode(share + "=" * (-len(share) % 4)).decode()
        if url != FOLDER_URL:
            raise web.HTTPNotFound()
        return web.json_response({"id": "root", "folder": {}, "parentReference": {"driveId": "d1"}})

    async def _children(self, request: web.Request) -> web.Response:
        self._check(request)
        item = unquote(request.match_info["item"])
        prefix = "" if item == "root" else item + "/"
        names: dict[str, dict] = {}
        for path, (content, ctag) in sorted(self.files.items()):
            if not path.startswith(prefix):
                continue
            rest = path[len(prefix) :]
            name = rest.split("/")[0]
            if "/" in rest:
                names[name] = {"id": prefix + name, "name": name, "folder": {}}
            else:
                names[name] = {
                    "id": path,
                    "name": name,
                    "file": {},
                    "size": len(content),
                    "cTag": ctag,
                    "webUrl": f"https://contoso.sharepoint.com/doc/{path}",
                }
        rows = list(names.values())
        page = int(request.query.get("page", "0"))
        body: dict = {"value": rows[page * 2 : page * 2 + 2]}
        if len(rows) > page * 2 + 2:
            host = "https://evil.example" if self.foreign_next else str(self.server.make_url(""))
            body["@odata.nextLink"] = f"{host.rstrip('/')}{request.path}?page={page + 1}"
        return web.json_response(body)

    async def _content(self, request: web.Request) -> web.Response:
        self._check(request)
        raise web.HTTPFound(f"/download/{quote(request.match_info['item'], safe='')}")

    async def _download(self, request: web.Request) -> web.Response:
        path = unquote(request.match_info["item"])
        self.downloads.append(path)
        self.download_auth.append(request.headers.get("Authorization"))
        return web.Response(body=self.files[path][0])

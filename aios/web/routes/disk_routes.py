import asyncio

from aiohttp import web

from aios.disk.folder_explorer import FolderExplorer
from aios.entities.users.permission import Permission
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes


class DiskRoutes(WebRoutes):
    """Settings → Folders, for administrators: the data, config and storages folders
    with their sizes, and what is in each folder of them. Names and sizes only, never
    a file's contents."""

    def __init__(self, explorer: FolderExplorer) -> None:
        self._explorer = explorer

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/disk", self._roots)
        app.router.add_get("/api/disk/{root}", self._listing)

    async def _roots(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        roots = await asyncio.to_thread(self._explorer.roots)
        return web.json_response([root.model_dump(mode="json") for root in roots])

    async def _listing(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        root = request.match_info["root"]
        path = request.query.get("path", "")
        try:
            listing = await asyncio.to_thread(self._explorer.listing, root, path)
        except KeyError as exc:
            raise web.HTTPNotFound(text=f"no folder {root}") from exc
        except ValueError as exc:
            raise web.HTTPBadRequest(text="not a folder inside it") from exc
        except FileNotFoundError as exc:
            raise web.HTTPNotFound(text="no such folder") from exc
        return web.json_response(listing.model_dump(mode="json"))

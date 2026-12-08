from pathlib import Path

from aiohttp import web

from aios.web.embed.embed_access import EmbedAccess
from aios.web.security_headers import CSP
from aios.web.web_routes import WebRoutes

NOT_BUILT = (
    "<!doctype html><title>ai-os</title><p>The embedded chat is not built. "
    "Run <code>npm run build</code> in <code>web/</code>, or use the Docker image.</p>"
)


class EmbedPageRoutes(WebRoutes):
    """The page an embedded chat's frame shows, `/embed/<id>`: the built
    `embed.html`, which only pages of the embed's `allowed_origins` may frame
    (`frame-ancestors`; `SecurityHeaders` then sends no `X-Frame-Options`). Every
    other page of the console stays unframeable."""

    def __init__(self, access: EmbedAccess, static_dir: Path) -> None:
        self._access = access
        self._static_dir = Path(static_dir)

    def register(self, app: web.Application) -> None:
        app.router.add_get("/embed/{id}", self._page)

    async def _page(self, request: web.Request) -> web.StreamResponse:
        embed = self._access.find(request.match_info["id"])
        if embed is None:
            raise web.HTTPNotFound(text="no such embedded chat")
        ancestors = " ".join(embed.allowed_origins)
        headers = {
            "Content-Security-Policy": CSP.replace(
                "frame-ancestors 'none'", f"frame-ancestors {ancestors}"
            ),
            # Shown inside another site's page: the address it asks for is ours to see.
            "Referrer-Policy": "strict-origin-when-cross-origin",
        }
        page = self._static_dir / "embed.html"
        if not page.is_file():
            return web.Response(text=NOT_BUILT, content_type="text/html", headers=headers)
        return web.FileResponse(page, headers=headers)

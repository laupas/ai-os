import base64
import hashlib
from collections.abc import Callable
from importlib.metadata import version

from aiohttp import web

from aios.config.app_config import AppConfig
from aios.entities.users.permission import Permission
from aios.web.api_docs.openapi_builder import OpenApiBuilder
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes

SWAGGER = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.17.14"
# The files of that very version (checked against npm's signed package), so a
# changed copy on the CDN does not run here.
BUNDLE_SRI = "sha384-wmyclcVGX/WhUkdkATwhaK1X1JtiNrr2EoYJ+diV3vj4v6OC5yCeSu+yW13SYJep"
CSS_SRI = "sha384-wxLW6kwyHktdDGr6Pv1zgm/VGJh99lfUbzSn6HNHBENZlCN7W602k9VkGdxuFvPn"
START = """
SwaggerUIBundle({
  url: "/api/openapi.json",
  dom_id: "#docs",
  deepLinking: true,
  // Changes need the X-Aios header; the sign-in is this browser's own.
  requestInterceptor: (r) => {
    r.headers["X-Aios"] = "1";
    r.credentials = "same-origin";
    return r;
  },
});
"""
START_HASH = base64.b64encode(hashlib.sha256(START.encode()).digest()).decode()
DOCS_CSP = (
    f"default-src 'self'; script-src 'self' 'sha256-{START_HASH}' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data: "
    "https://cdn.jsdelivr.net; connect-src 'self'; frame-ancestors 'none'"
)
PAGE = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ai-os API</title>
<link rel="stylesheet" href="{SWAGGER}/swagger-ui.css"
  integrity="{CSS_SRI}" crossorigin="anonymous">
</head>
<body>
<div id="docs"></div>
<script src="{SWAGGER}/swagger-ui-bundle.js"
  integrity="{BUNDLE_SRI}" crossorigin="anonymous"></script>
<script>{START}</script>
</body>
</html>"""


class ApiDocsRoutes(WebRoutes):
    """The console's API as OpenAPI, and a Swagger page to read and try it. Only
    while `api_docs.enabled` is on (checked on every request, so the switch applies
    at once), and only for administrators: otherwise 404."""

    def __init__(self, live: Callable[[], AppConfig], builder: OpenApiBuilder) -> None:
        self._live = live
        self._builder = builder

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/openapi.json", self._spec)
        app.router.add_get("/api/docs", self._page)

    async def _spec(self, request: web.Request) -> web.Response:
        """The OpenAPI description of this API."""
        self._check(request)
        return web.json_response(self._builder.build(request.app, version("aios")))

    async def _page(self, request: web.Request) -> web.Response:
        """This page."""
        self._check(request)
        # Swagger UI comes from its CDN, pinned by hash, and starts with an inline
        # script the CSP allows by its hash alone.
        return web.Response(
            text=PAGE, content_type="text/html", headers={"Content-Security-Policy": DOCS_CSP}
        )

    def _check(self, request: web.Request) -> None:
        if not self._live().api_docs.enabled:
            raise web.HTTPNotFound(text="the API docs are off: Settings → General")
        WebAuth.caller(request, Permission.ADMINISTER)

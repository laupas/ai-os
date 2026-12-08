from aiohttp import web
from aiohttp.test_utils import TestServer

from aios.connectors.oauth_client import OAuthClient


async def test_an_issuer_with_a_path_is_found_where_rfc_8414_puts_it() -> None:
    """monday's MCP server names `https://auth.monday.com/mcp` as its authorization
    server and serves the metadata at `/.well-known/oauth-authorization-server/mcp`."""
    app = web.Application()
    server = TestServer(app)

    def base() -> str:
        return str(server.make_url("")).rstrip("/")

    async def resource(_: web.Request) -> web.Response:
        return web.json_response(
            {"resource": f"{base()}/mcp", "authorization_servers": [f"{base()}/auth"]}
        )

    async def metadata(_: web.Request) -> web.Response:
        return web.json_response(
            {
                "issuer": f"{base()}/auth",
                "authorization_endpoint": f"{base()}/authorize",
                "token_endpoint": f"{base()}/token",
                "registration_endpoint": f"{base()}/register",
                "token_endpoint_auth_methods_supported": ["none"],
            }
        )

    app.router.add_get("/.well-known/oauth-protected-resource", resource)
    app.router.add_get("/.well-known/oauth-authorization-server/auth", metadata)
    await server.start_server()
    try:
        meta = await OAuthClient().discover(f"{base()}/mcp")
        assert meta.resource == f"{base()}/mcp"
        assert meta.authorization_endpoint == f"{base()}/authorize"
        assert meta.registration_endpoint == f"{base()}/register"
    finally:
        await server.close()


def test_the_old_place_after_the_path_is_still_tried() -> None:
    urls = OAuthClient._metadata_urls("https://auth.example.com/mcp/")
    assert urls[0] == "https://auth.example.com/.well-known/oauth-authorization-server/mcp"
    assert "https://auth.example.com/mcp/.well-known/oauth-authorization-server" in urls
    assert OAuthClient._metadata_urls("https://auth.example.com") == [
        "https://auth.example.com/.well-known/oauth-authorization-server",
        "https://auth.example.com/.well-known/openid-configuration",
    ]

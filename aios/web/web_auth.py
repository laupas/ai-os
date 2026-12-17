import logging

from aiohttp import web

from aios.config_repo.change_author import ChangeAuthor
from aios.config_repo.current_author import CurrentAuthor
from aios.entities.tokens.token_kind import TokenKind
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.tokens.api_tokens import CURRENT_TOKEN, ApiTokens
from aios.users.authorizer import Authorizer
from aios.web.embed.embed_auth import EmbedAuth
from aios.web.login.new_user_policy import NewUserPolicy
from aios.web.web_caller import WebCaller
from aios.web.web_identity import WebIdentity

log = logging.getLogger(__name__)

CHANNEL = "web"
CALLER = web.RequestKey("aios.caller", WebCaller)
CSRF_HEADER = "X-Aios"
# A server sending the browser back after an OAuth sign-in cannot add the header;
# its single-use state is the check there instead.
NO_CSRF_PATHS = frozenset({"/api/oauth/callback"})
# With the console's own login, what a browser needs before signing in.
LOGIN_PATHS = frozenset({"/", "/api/login", "/api/logout"})
LOGIN_PREFIXES = ("/static/", "/api/login/sso/")
# A connector's OAuth sign-in coming back. A provider answering with a cross-site
# POST (form_post) arrives without the session cookie (SameSite=Lax); the route
# then proves the browser with a state cookie of its own instead.
OPTIONAL_PATHS = frozenset({"/api/oauth/callback"})
# Called by programs, not people: each route checks its own token.
HOOK_PREFIXES = ("/hooks/",)
# The console's API, which a program may call with an API token instead of a cookie.
API_PREFIX = "/api/"
# ai-os as an MCP server: only ever with an MCP token, never the console's cookie.
MCP_PATH = "/mcp"
READING = frozenset({"GET", "HEAD"})


class WebAuth:
    """Decides who a request is from and what they may do.

    A request is let in when its email is the `web` account of a user with the
    `chat` permission. Anything that changes state must also carry the `X-Aios`
    header, which a page on another site cannot add without CORS, and this server
    answers no CORS.

    Behind a proxy with `create_users`, `new_users` makes a user for an address
    nobody has yet (see `NewUserPolicy`).

    With `login_page` (the console's own login), the page, its scripts and the
    login routes are served to anyone, so a browser can sign in.

    `/hooks/` is let through without an identity: those routes prove the caller
    with a token of their own, and have no session a CSRF check could protect.

    `/embed/` is an embedded chat's, decided by `EmbedAuth` from a bearer token and
    never from the console's cookie; without one (no own login), it does not exist.

    `/api/` with `Authorization: Bearer` is a program with an API token
    (`TokenKind.API`): it comes in as the token's user, with `Authorizer.token_rights`
    (never `administer`), and only reads when the token is read-only. A bearer
    header decides alone: a cookie sent beside it does not count, and a wrong token
    is refused rather than falling back to the cookie. No CSRF check, since a
    browser never adds that header by itself.

    `/mcp` takes an MCP token (`TokenKind.MCP`) and nothing else: without one it
    answers 401 with `WWW-Authenticate: Bearer`, as an MCP client expects, and a
    cookie never opens it, so no page in a browser can drive it.
    """

    def __init__(
        self,
        identity: WebIdentity,
        users: Collection[User],
        authorizer: Authorizer,
        login_page: bool = False,
        new_users: NewUserPolicy | None = None,
        embeds: EmbedAuth | None = None,
        tokens: ApiTokens | None = None,
    ) -> None:
        self._embeds = embeds
        self._tokens = tokens
        self._identity = identity
        self._users = users
        self._authorizer = authorizer
        self._login_page = login_page
        self._new_users = new_users

    @web.middleware
    async def middleware(self, request: web.Request, handler):  # type: ignore[no-untyped-def]
        if request.path.startswith(HOOK_PREFIXES):
            return await handler(request)
        if EmbedAuth.handles(request.path):
            return await self._embedded(request, handler)
        bearer = ApiTokens.bearer_of(request)
        if request.path == MCP_PATH:
            return await self._with_token(request, handler, bearer, TokenKind.MCP)
        if bearer is not None and request.path.startswith(API_PREFIX):
            return await self._with_token(request, handler, bearer, TokenKind.API)
        if self._login_page and self._open(request.path):
            self._check_csrf(request)
            return await handler(request)
        caller = await self._caller(request)
        if caller is None and request.path in OPTIONAL_PATHS:
            return await handler(request)
        if caller is None:
            raise web.HTTPForbidden(text="Not allowed. Ask the owner to add your web account.")
        self._check_csrf(request)
        request[CALLER] = caller
        # Configuration this request changes is committed in the caller's name.
        CurrentAuthor.set(ChangeAuthor(name=caller.user.name, email=caller.account.address))
        return await handler(request)

    async def _embedded(self, request: web.Request, handler):  # type: ignore[no-untyped-def]
        if self._embeds is None:
            raise web.HTTPNotFound(text="embedded chats need the console's own login")
        if EmbedAuth.is_open(request.path):
            return await handler(request)
        caller = await self._embeds.caller(request)
        if caller is None:
            raise web.HTTPUnauthorized(text="sign in again")
        request[CALLER] = caller
        CurrentAuthor.set(ChangeAuthor(name=caller.user.name, email=caller.account.address))
        return await handler(request)

    async def _with_token(  # type: ignore[no-untyped-def]
        self, request: web.Request, handler, bearer: str | None, kind: TokenKind
    ):
        token = self._tokens.read(bearer, kind) if self._tokens else None
        user = self._users.get(token.user_id) if token and token.user_id else None
        if token is None or user is None or not self._authorizer.has(user, Permission.CHAT):
            raise web.HTTPUnauthorized(
                text="no such token, or it ended", headers={"WWW-Authenticate": "Bearer"}
            )
        if kind is TokenKind.MCP and not self._authorizer.has(user, Permission.MCP):
            raise web.HTTPForbidden(text="you may not use ai-os over MCP (the mcp right)")
        if token.read_only and request.method not in READING:
            raise web.HTTPForbidden(text="this token may only read")
        account = next((a for a in user.accounts if a.channel == CHANNEL), None)
        if account is None:
            raise web.HTTPUnauthorized(text="the token's user has no web account")
        await self._tokens.touch(token, request)  # type: ignore[union-attr]
        request[CURRENT_TOKEN] = token
        request[CALLER] = WebCaller(
            user=user,
            account=ChannelAccount(channel=CHANNEL, address=account.address),
            permissions=self._authorizer.token_rights(user),
            token_id=ApiTokens.public_id(token),
        )
        CurrentAuthor.set(
            ChangeAuthor(name=f"{user.name} (token {token.name})", email=account.address)
        )
        return await handler(request)

    @staticmethod
    def caller_if_any(request: web.Request) -> WebCaller | None:
        """The caller on a route in `OPTIONAL_PATHS`, which may have none."""
        return request.get(CALLER)

    @staticmethod
    def caller(request: web.Request, permission: Permission = Permission.CHAT) -> WebCaller:
        caller = request[CALLER]
        if not caller.can(permission):
            raise web.HTTPForbidden(text=f"needs the {permission} permission")
        return caller

    @staticmethod
    def caller_any(request: web.Request, *permissions: Permission) -> WebCaller:
        """The caller, who must have at least one of `permissions`."""
        caller = request[CALLER]
        if not any(caller.can(p) for p in permissions):
            raise web.HTTPForbidden(text=f"needs one of: {', '.join(permissions)}")
        return caller

    @staticmethod
    def _open(path: str) -> bool:
        return path in LOGIN_PATHS or path.startswith(LOGIN_PREFIXES)

    @staticmethod
    def _check_csrf(request: web.Request) -> None:
        if (
            request.method not in {"GET", "HEAD"}
            and request.path not in NO_CSRF_PATHS
            and request.headers.get(CSRF_HEADER) != "1"
        ):
            raise web.HTTPForbidden(text="missing X-Aios header")

    async def _caller(self, request: web.Request) -> WebCaller | None:
        email = await self._identity.email_of(request)
        if email is None:
            return None
        wanted = email.casefold()
        user = self._users.find(
            lambda u: any(
                a.channel == CHANNEL and a.address.casefold() == wanted for a in u.accounts
            )
        )
        if user is None and self._new_users is not None:
            user = await self._new_users.user_for(email)
        if user is None or not self._authorizer.has(user, Permission.CHAT):
            log.warning("web: refused %s", email)
            return None
        account = next(
            a for a in user.accounts if a.channel == CHANNEL and a.address.casefold() == wanted
        )
        return WebCaller(
            user=user,
            account=ChannelAccount(channel=CHANNEL, address=account.address),
            permissions=self._authorizer.permissions_of(user),
        )

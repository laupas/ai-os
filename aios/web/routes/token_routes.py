from datetime import timedelta

from aiohttp import web

from aios.audit.audit_trail import AuditTrail
from aios.entities.audit.audit_action import AuditAction
from aios.entities.tokens.api_token import ApiToken
from aios.entities.tokens.token_kind import TokenKind
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.tokens.api_tokens import ApiTokens
from aios.users.authorizer import Authorizer
from aios.web.embed.embed_auth import GUEST_MODE
from aios.web.request_body import RequestBody
from aios.web.token_request import TokenRequest
from aios.web.web_auth import WebAuth
from aios.web.web_caller import WebCaller
from aios.web.web_routes import WebRoutes


class TokenRoutes(WebRoutes):
    """The tokens that carry a user's rights (`ApiTokens`): an API token they made,
    an embedded chat's frame they signed in, a trigger's webhook. Everyone sees,
    makes and ends their own; an administrator sees and ends anyone's (`?user=<id>`)
    and sees all of them at once, runners' included (`?all=1`), though not the
    visitors of anonymous embedded chats, who are nobody in particular. An
    administrator also makes an API or MCP token for someone else (`user_id`): it
    carries that user's rights, not the administrator's, and an MCP token needs that
    user to have the mcp right.

    An API token is shown once, when it is made, and only the public id goes to the
    console afterwards, never the token or its hash. Making or ending one needs the
    console's own sign-in: a token never makes or ends tokens. Both are recorded in
    the audit trail."""

    def __init__(
        self,
        tokens: ApiTokens,
        users: Collection[User],
        trail: AuditTrail,
        authorizer: Authorizer,
    ) -> None:
        self._tokens = tokens
        self._users = users
        self._trail = trail
        self._authorizer = authorizer

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/tokens", self._list)
        app.router.add_post("/api/tokens", self._create)
        app.router.add_delete("/api/tokens/{id}", self._end)

    async def _list(self, request: web.Request) -> web.Response:
        """The live tokens of the caller, of `?user=`, or with `?all=1` everyone's
        (both for an administrator)."""
        if request.query.get("all"):
            WebAuth.caller(request, Permission.ADMINISTER)
            names = {u.id: u.name for u in self._users.all()}
            rows = [
                {**self._row(t), "user": names.get(t.user_id or "", t.user_id)}
                for t in sorted(
                    self._everyones(), key=lambda t: t.last_used_at or t.created_at, reverse=True
                )
            ]
            return web.json_response({"tokens": rows})
        user_id = self._whose(request)
        return web.json_response({"tokens": [self._row(t) for t in self._tokens.of_user(user_id)]})

    async def _create(self, request: web.Request) -> web.Response:
        """A new API or MCP token for the caller, or for `user_id` (an administrator
        only), answered once as `token`."""
        caller = self._signed_in(request)
        body = await RequestBody.parse(request, TokenRequest)
        kind = TokenKind(body.kind)
        owner = self._owner(request, caller, body.user_id)
        if kind is TokenKind.MCP and not self._authorizer.has(owner, Permission.MCP):
            raise web.HTTPForbidden(text="making an MCP token needs the mcp right")
        entity, token = await self._tokens.issue(
            kind,
            user_id=owner.id,
            name=body.name.strip(),
            lifetime=timedelta(days=body.days),
            read_only=body.read_only and kind is TokenKind.API,
            created_by=caller.user.id,
            request=request,
        )
        whose = "" if owner.id == caller.user.id else f" for {owner.name}"
        await self._trail.record(
            "tokens", f"{kind.value} {entity.name}{whose}", AuditAction.CREATED
        )
        return web.json_response({"token": token, **self._row(entity)}, status=201)

    def _owner(self, request: web.Request, caller: WebCaller, user_id: str | None) -> User:
        """Whose the new token is: the caller's, or for an administrator anyone's."""
        if not user_id or user_id == caller.user.id:
            return caller.user
        WebAuth.caller(request, Permission.ADMINISTER)
        user = self._users.get(user_id)
        if user is None:
            raise web.HTTPNotFound(text="no such user")
        return user

    async def _end(self, request: web.Request) -> web.Response:
        """Ends one: whatever uses it is refused from the next request on."""
        self._signed_in(request)
        public_id = request.match_info["id"]
        if request.query.get("all"):
            WebAuth.caller(request, Permission.ADMINISTER)
            mine = self._everyones()
        else:
            mine = self._tokens.of_user(self._whose(request))
        found = next((t for t in mine if ApiTokens.public_id(t) == public_id), None)
        if found is None:
            raise web.HTTPNotFound(text="no such token")
        await self._tokens.revoke(found.id)
        await self._trail.record(
            "tokens", f"{found.kind.value} {found.name or public_id}", AuditAction.DELETED
        )
        return web.json_response({"ok": True})

    def _everyones(self) -> list[ApiToken]:
        return [t for t in self._tokens.all_live() if t.mode != GUEST_MODE]

    @staticmethod
    def _signed_in(request: web.Request) -> WebCaller:
        caller = WebAuth.caller(request)
        if caller.token_id is not None:
            raise web.HTTPForbidden(text="tokens are made and ended in the console")
        return caller

    def _whose(self, request: web.Request) -> str:
        caller = WebAuth.caller(request)
        user_id = request.query.get("user") or caller.user.id
        if user_id != caller.user.id:
            WebAuth.caller(request, Permission.ADMINISTER)
            if self._users.get(user_id) is None:
                raise web.HTTPNotFound(text="no such user")
        return user_id

    def _row(self, token: ApiToken) -> dict:
        """What the console shows of a token; `made_by` names the administrator who
        made it for its user, and is null for one its user made themselves."""
        made_by = None
        if token.created_by and token.user_id and token.created_by != token.user_id:
            maker = self._users.get(token.created_by)
            made_by = maker.name if maker else token.created_by
        return {
            "id": ApiTokens.public_id(token),
            "kind": token.kind.value,
            "name": token.name,
            "subject": token.subject,
            "read_only": token.read_only,
            "created_at": token.created_at.isoformat(),
            "expires_at": token.expires_at.isoformat() if token.expires_at else None,
            "last_used_at": token.last_used_at.isoformat() if token.last_used_at else None,
            "last_used_from": token.last_used_from,
            "made_by": made_by,
        }

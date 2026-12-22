from aiohttp import web

from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.users.authorizer import Authorizer
from aios.web.login.web_passkeys import WebPasskeys
from aios.web.login.web_passwords import WebPasswords
from aios.web.login.web_sessions import CURRENT, WebSessions
from aios.web.login.web_totps import WebTotps
from aios.web.password_request import PasswordRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_caller import WebCaller
from aios.web.web_routes import WebRoutes


class PasswordRoutes(WebRoutes):
    """Passwords for the console's own login. Anyone may change their own (with the
    current one, if they have one); `manage_people` sets and clears other people's,
    and an administrator's only by another administrator, who may also remove
    someone's authenticator app or passkeys (a lost phone) the same way. The hash never leaves
    ai-os: the console learns only who has a password and who an app."""

    def __init__(
        self,
        passwords: WebPasswords,
        users: Collection[User],
        authorizer: Authorizer,
        sessions: WebSessions | None = None,
        totps: WebTotps | None = None,
        passkeys: WebPasskeys | None = None,
    ) -> None:
        self._passkeys = passkeys
        self._sessions = sessions
        self._totps = totps
        self._passwords = passwords
        self._users = users
        self._authorizer = authorizer

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/passwords", self._list)
        app.router.add_put("/api/me/password", self._set_own)
        app.router.add_put("/api/passwords/{id}", self._set)
        app.router.add_delete("/api/passwords/{id}", self._clear)
        app.router.add_delete("/api/passwords/{id}/totp", self._clear_totp)
        app.router.add_delete("/api/passwords/{id}/passkeys", self._clear_passkeys)

    async def _list(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        mine = self._passwords.has(caller.user.id)
        if not caller.can(Permission.MANAGE_PEOPLE):
            return web.json_response(
                {"mine": mine, "users": None, "totp_users": None, "passkey_users": None}
            )
        return web.json_response(
            {
                "mine": mine,
                "users": self._passwords.user_ids(),
                "totp_users": self._totps.user_ids() if self._totps else [],
                "passkey_users": self._passkeys.user_ids() if self._passkeys else [],
            }
        )

    async def _set_own(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        body = await RequestBody.parse(request, PasswordRequest)
        user_id = caller.user.id
        if self._passwords.has(user_id) and not await self._passwords.verify(
            user_id, body.current or ""
        ):
            raise web.HTTPForbidden(text="the current password is wrong")
        await self._store(user_id, body.password, caller)
        if self._sessions is not None:  # every other browser of theirs
            await self._sessions.end_all(user_id, keep=request.get(CURRENT))
        return web.json_response({"ok": True})

    async def _set(self, request: web.Request) -> web.Response:
        caller, user = self._target(request)
        body = await RequestBody.parse(request, PasswordRequest)
        await self._store(user.id, body.password, caller)
        if self._sessions is not None:
            await self._sessions.end_all(user.id)
        return web.json_response({"ok": True})

    async def _clear(self, request: web.Request) -> web.Response:
        _, user = self._target(request)
        await self._passwords.clear(user.id)
        return web.json_response({"ok": True})

    async def _clear_totp(self, request: web.Request) -> web.Response:
        _, user = self._target(request)
        if self._totps is not None:
            await self._totps.clear(user.id)
        return web.json_response({"ok": True})

    async def _clear_passkeys(self, request: web.Request) -> web.Response:
        _, user = self._target(request)
        if self._passkeys is not None:
            await self._passkeys.clear(user.id)
        return web.json_response({"ok": True})

    def _target(self, request: web.Request) -> tuple[WebCaller, User]:
        caller = WebAuth.caller(request, Permission.MANAGE_PEOPLE)
        user = self._users.get(request.match_info["id"])
        if user is None:
            raise web.HTTPNotFound(text="no such user")
        # Setting someone's password is signing in as them: never further than the
        # caller reaches, so a guarded right's holder is an administrator's to reset.
        powerful = [p for p in Permission if p.guarded and self._authorizer.has_eligible(user, p)]
        if powerful and not caller.can(Permission.ADMINISTER):
            raise web.HTTPForbidden(
                text=f"only an administrator sets the password of someone who may {powerful[0]}"
            )
        return caller, user

    async def _store(self, user_id: str, password: str, caller: WebCaller) -> None:
        try:
            await self._passwords.set(user_id, password, caller.account.address)
        except ValueError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc

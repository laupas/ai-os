import logging

from aiohttp import web

from aios.entities.users.web_passkey import WebPasskey
from aios.web.login.code_messenger import CodeMessenger
from aios.web.login.passkey_party import PasskeyParty
from aios.web.login.web_passkeys import WebPasskeys
from aios.web.passkey_request import PasskeyRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes

log = logging.getLogger(__name__)

ADDED = (
    'A passkey "{name}" was just added to your ai-os account. If that was not you, '
    "remove it under your name in the console and tell an administrator."
)


class PasskeyRoutes(WebRoutes):
    """One's own passkeys: list, add, remove. Anyone signed in to the console may
    add one; ai-os then tells them on their chat, so a passkey added from a
    browser left signed in does not go unnoticed. Removing someone else's is
    `PasswordRoutes`'. The console learns names and dates, never a key."""

    def __init__(
        self,
        passkeys: WebPasskeys,
        public_url: str | None,
        messenger: CodeMessenger | None = None,
    ) -> None:
        self._passkeys = passkeys
        self._party = PasskeyParty.of(public_url)
        self._messenger = messenger

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/me/passkeys", self._list)
        app.router.add_post("/api/me/passkeys/options", self._options)
        app.router.add_post("/api/me/passkeys", self._add)
        app.router.add_delete("/api/me/passkeys/{id}", self._remove)

    async def _list(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        return web.json_response(
            {
                "available": self._party is not None,
                "passkeys": [self._json(p) for p in self._passkeys.of_user(caller.user.id)],
            }
        )

    async def _options(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        options = self._passkeys.registration_options(
            caller.user, caller.account.address, self._needed()
        )
        return web.json_response(options)

    async def _add(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        body = await RequestBody.parse(request, PasskeyRequest)
        try:
            passkey = await self._passkeys.register(
                caller.user, self._needed(), body.credential, body.name
            )
        except ValueError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc
        log.info("web: %s added a passkey (%s)", caller.user.name, passkey.name)
        if self._messenger is not None:
            try:
                await self._messenger.send(caller.user, ADDED.format(name=passkey.name))
            except Exception:  # noqa: BLE001 - a notice, never the reason a passkey fails
                log.exception("web: could not tell %s about the new passkey", caller.user.name)
        return web.json_response(self._json(passkey))

    async def _remove(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        if not await self._passkeys.remove(caller.user.id, request.match_info["id"]):
            raise web.HTTPNotFound(text="no such passkey")
        return web.json_response({"ok": True})

    def _needed(self) -> PasskeyParty:
        if self._party is None:
            raise web.HTTPConflict(text="passkeys need web.public_url (an https address)")
        return self._party

    @staticmethod
    def _json(p: WebPasskey) -> dict[str, object]:
        return {
            "id": p.id,
            "name": p.name,
            "created_at": p.created_at.isoformat(),
            "last_used_at": p.last_used_at.isoformat() if p.last_used_at else None,
            "backed_up": p.backed_up,
        }

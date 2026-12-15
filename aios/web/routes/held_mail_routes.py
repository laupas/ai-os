from aiohttp import web

from aios.channels.mail.held_mail_releases import HeldMailReleases
from aios.channels.mail.mail_hold import MailHold
from aios.entities.users.permission import Permission
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes


class HeldMailRoutes(WebRoutes):
    """Mail held for an administrator (Settings → Channels → Mail): the list, and
    Release or Delete. Release hands the mail to the inbox again with its
    authentication result waived, which is an administrator vouching for it; its
    sender must be a user by then (or a route take anyone). The mail itself is
    never shown here, only who sent it and why it was held."""

    def __init__(self, hold: MailHold, releases: HeldMailReleases) -> None:
        self._hold = hold
        self._releases = releases

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/mail/held", self._list)
        app.router.add_post("/api/mail/held/{id}/release", self._release)
        app.router.add_delete("/api/mail/held/{id}", self._delete)

    async def _list(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        return web.json_response([h.model_dump(mode="json") for h in self._hold.list()])

    async def _release(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        held_id = request.match_info["id"]
        if self._hold.get(held_id) is None:
            raise web.HTTPNotFound(text="no such held mail")
        self._releases.offer(held_id)
        return web.json_response({"ok": True})

    async def _delete(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        if not await self._hold.delete(request.match_info["id"]):
            raise web.HTTPNotFound(text="no such held mail")
        return web.json_response({"ok": True})

import logging
from datetime import timedelta

from aiohttp import web

from aios.audit.audit_trail import AuditTrail
from aios.entities.audit.audit_action import AuditAction
from aios.entities.embeds.embed import Embed
from aios.entities.tokens.token_kind import TokenKind
from aios.tokens.api_tokens import ApiTokens
from aios.web.embed.embed_access import EmbedAccess
from aios.web.embed.embed_auth import GUEST_MODE
from aios.web.embed.embed_handoff import EmbedHandoff
from aios.web.embed.embed_handoffs import EmbedHandoffs
from aios.web.handoff_confirm_request import HandoffConfirmRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes

log = logging.getLogger(__name__)

SECRET_HEADER = "X-Handoff-Secret"

MAX_GUESTS = 2000
"""Live visitor tokens an anonymous embed keeps at most."""


class EmbedSignInRoutes(WebRoutes):
    """Signing an embedded chat's frame in (`EmbedHandoffs`).

    The frame's side, open to anyone: `/embed/<id>/info` (what to show before
    signing in), starting a handoff, and collecting its token with the secret; for
    an anonymous embed, a guest token instead (`/guest`).
    The console's side, for a signed-in user: what a handoff is for, and its
    confirmation, which is recorded in the audit trail. Signing out ends the
    frame's token. Without the console's own login there are no `handoffs`, and
    no embedded chats.
    """

    def __init__(
        self,
        access: EmbedAccess,
        handoffs: EmbedHandoffs | None,
        tokens: ApiTokens,
        trail: AuditTrail,
    ) -> None:
        self._access = access
        self._handoffs = handoffs
        self._tokens = tokens
        self._trail = trail

    def register(self, app: web.Application) -> None:
        app.router.add_get("/embed/{id}/info", self._info)
        app.router.add_post("/embed/{id}/handoffs", self._start)
        app.router.add_post("/embed/{id}/guest", self._guest)
        app.router.add_get("/embed/{id}/handoffs/{handoff}", self._collect)
        app.router.add_post("/embed/{id}/logout", self._logout)
        app.router.add_get("/api/embeds/{id}/handoffs/{handoff}", self._describe)
        app.router.add_post("/api/embeds/{id}/handoffs/{handoff}", self._confirm)

    async def _info(self, request: web.Request) -> web.Response:
        """What the frame shows before anything else, and how it looks. The script
        on another site's page reads it too (for the chat button), so a page of the
        embed's own sites may read it across origins: only this, never with
        credentials, and no other route answers CORS. Open to anyone, so it leaves
        out the embed's `allowed_origins`: which sites carry the chat is not told
        here (the frame relies on `frame-ancestors` instead)."""
        embed = self._embed(request)
        headers = {"Vary": "Origin"}
        origin = request.headers.get("Origin")
        if origin and embed.allows(origin):
            headers["Access-Control-Allow-Origin"] = origin
        return web.json_response(
            {
                "title": embed.title,
                "greeting": embed.greeting,
                "access": embed.access,
                "appearance": embed.appearance.model_dump(mode="json"),
                "images": embed.allow_images,
                "voice": embed.allow_voice,
            },
            headers=headers,
        )

    async def _guest(self, request: web.Request) -> web.Response:
        """A token for an anonymous visitor, without any login: the embed's guest
        user, for this embed only. Counted per address like a login."""
        self._signing_in()
        embed = self._embed(request)
        guest = self._access.guest(embed)
        if guest is None:
            if embed.anonymous:
                # The visitor is told only that it needs a sign-in; the reason is for
                # whoever runs ai-os (a guest user with more rights than chat, ...).
                log.warning("embed %s: no guest session: %s", embed.id, self._guest_problem(embed))
            raise web.HTTPForbidden(text="this embedded chat needs a sign-in")
        # Anyone may ask for one: past a limit per embed, the visitors seen longest
        # ago make room, rather than the store growing with every request.
        await self._tokens.keep_newest(TokenKind.EMBED, embed.id, GUEST_MODE, MAX_GUESTS - 1)
        _, token = await self._tokens.issue(
            TokenKind.EMBED,
            user_id=guest.id,
            subject=embed.id,
            name=f"visitor of {embed.id}",
            mode=GUEST_MODE,
            lifetime=timedelta(hours=embed.session_hours),
            request=request,
        )
        return web.json_response({"token": token}, status=201)

    async def _start(self, request: web.Request) -> web.Response:
        embed = self._embed(request)
        if embed.anonymous:
            raise web.HTTPConflict(text="this embedded chat is anonymous: no sign-in")
        handoff, secret = self._signing_in().start(embed)
        return web.json_response(
            {
                "id": handoff.id,
                "secret": secret,
                "code": handoff.code,
                "expires_at": handoff.expires_at.isoformat(),
            },
            status=201,
        )

    async def _collect(self, request: web.Request) -> web.Response:
        embed = self._embed(request)
        token = self._signing_in().collect(
            request.match_info["handoff"], embed.id, request.headers.get(SECRET_HEADER, "")
        )
        if token is None:
            return web.json_response({"waiting": True}, status=202)
        return web.json_response({"token": token})

    async def _logout(self, request: web.Request) -> web.Response:
        WebAuth.caller(request)
        await self._tokens.end(ApiTokens.bearer_of(request))
        return web.json_response({"ok": True})

    async def _describe(self, request: web.Request) -> web.Response:
        embed, handoff = self._pending(request)
        return web.json_response(
            {
                "embed": embed.id,
                "title": embed.title,
                "agent": embed.agent,
                "allowed_origins": embed.allowed_origins,
            }
        )

    async def _confirm(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        embed, handoff = self._pending(request)
        body = await RequestBody.parse(request, HandoffConfirmRequest)
        await self._signing_in().confirm(handoff, embed, caller.user, body.code, request)
        await self._trail.record(
            "embed", embed.id, AuditAction.PERFORMED, detail="signed a frame in"
        )
        return web.json_response({"ok": True})

    def _pending(self, request: web.Request) -> tuple[Embed, EmbedHandoff]:
        """The embed and handoff a console user is asked about, if they may use it."""
        caller = WebAuth.caller(request)
        embed = self._embed(request)
        refusal = self._access.refusal(caller.user, embed)
        if refusal is not None:
            raise web.HTTPForbidden(text=refusal)
        handoff = self._signing_in().pending(request.match_info["handoff"], embed.id)
        if handoff is None:
            raise web.HTTPNotFound(text="this sign-in expired or was used; start again")
        return embed, handoff

    def _guest_problem(self, embed: Embed) -> str:
        if embed.guest_user is None:
            return "no guest user is set"
        user = self._access.guest_user(embed)
        if user is None:
            return f"the guest user {embed.guest_user} does not exist"
        return self._access.guest_problem(user, embed) or "unknown"

    def _signing_in(self) -> EmbedHandoffs:
        if self._handoffs is None:
            raise web.HTTPNotFound(text="embedded chats need the console's own login")
        return self._handoffs

    def _embed(self, request: web.Request) -> Embed:
        embed = self._access.find(request.match_info["id"])
        if embed is None:
            raise web.HTTPNotFound(text="no such embedded chat")
        return embed

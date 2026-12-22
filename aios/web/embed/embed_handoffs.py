import hashlib
import hmac
import secrets
from datetime import timedelta

from aiohttp import web

from aios.common.clock import Clock
from aios.entities.embeds.embed import Embed
from aios.entities.tokens.token_kind import TokenKind
from aios.entities.users.user import User
from aios.tokens.api_tokens import ApiTokens
from aios.web.embed.embed_handoff import EmbedHandoff
from aios.web.login.console_logins import ConsoleLogins
from aios.web.login.web_sessions import WebSessions

LIFETIME = timedelta(minutes=3)
MAX_PENDING = 500
MAX_TRIES = 3


class EmbedHandoffs:
    """Signs a frame on another site's page in without a cookie and without the
    frame ever showing a login.

    The frame `start`s a handoff and opens the console in a window of its own with
    the handoff's id. There, the user signs in as always (any login) and `confirm`s
    it; that makes a token for this one embed (`TokenKind.EMBED`). The frame
    `collect`s the token with the secret only it got, once. The window cannot hand
    the token over itself: a sign-in through another site drops its link to the
    frame (`Cross-Origin-Opener-Policy`).

    Someone could send a victim the link of a handoff they started. The window
    therefore names the embed and asks for the code the frame shows (never showing
    it itself, so a click is not enough), gives up after `MAX_TRIES` wrong codes, a
    handoff lives only minutes, and its token opens only that embed's chat.
    """

    def __init__(
        self, tokens: ApiTokens, login: ConsoleLogins, sessions: WebSessions, clock: Clock
    ) -> None:
        self._tokens = tokens
        self._login = login
        self._sessions = sessions
        self._clock = clock
        self._pending: dict[str, EmbedHandoff] = {}

    def start(self, embed: Embed) -> tuple[EmbedHandoff, str]:
        """A new handoff, and the secret its frame collects with."""
        self._prune()
        if len(self._pending) >= MAX_PENDING:
            raise web.HTTPTooManyRequests(text="too many sign-ins under way; try again shortly")
        secret = secrets.token_urlsafe(32)
        handoff = EmbedHandoff(
            id=secrets.token_urlsafe(16),
            embed_id=embed.id,
            secret_sha256=self._hash(secret),
            code=f"{secrets.randbelow(10000):04d}",
            expires_at=self._clock.now() + LIFETIME,
        )
        self._pending[handoff.id] = handoff
        return handoff, secret

    def pending(self, handoff_id: str, embed_id: str) -> EmbedHandoff | None:
        """The handoff waiting for a confirmation, if it is one of this embed."""
        self._prune()
        handoff = self._pending.get(handoff_id)
        if handoff is None or handoff.embed_id != embed_id or handoff.user_id is not None:
            return None
        return handoff

    async def confirm(
        self, handoff: EmbedHandoff, embed: Embed, user: User, code: str, request: web.Request
    ) -> None:
        """Signs the frame in for `user` if `code` is the one the frame shows;
        `HTTPForbidden` otherwise, and the handoff is dropped after `MAX_TRIES`. The
        token is bound to the login of the console session confirming it."""
        session = self._sessions.current(request)
        if session is None or session.user_id != user.id:
            raise web.HTTPForbidden(text="confirm it in the console, signed in")
        if not hmac.compare_digest(code.strip().encode(), handoff.code.encode()):
            tries = handoff.tries + 1
            if tries >= MAX_TRIES:
                self._pending.pop(handoff.id, None)
                raise web.HTTPForbidden(text="wrong code too often; start the sign-in again")
            self._pending[handoff.id] = handoff.model_copy(update={"tries": tries})
            raise web.HTTPForbidden(text="that is not the code the chat shows")
        _, token = await self._tokens.issue(
            TokenKind.EMBED,
            user_id=user.id,
            subject=embed.id,
            name=f"embedded chat {embed.id}",
            mode=session.mode,
            stamp=self._login.stamp(session.mode, user),
            lifetime=timedelta(hours=embed.session_hours),
            created_by=user.id,
            request=request,
        )
        self._pending[handoff.id] = handoff.model_copy(update={"user_id": user.id, "token": token})

    def collect(self, handoff_id: str, embed_id: str, secret: str) -> str | None:
        """The token once confirmed (and the handoff is gone then); None while it
        waits. `HTTPNotFound` for a wrong id, embed or secret, or one that expired."""
        self._prune()
        handoff = self._pending.get(handoff_id)
        if (
            handoff is None
            or handoff.embed_id != embed_id
            or not hmac.compare_digest(handoff.secret_sha256, self._hash(secret))
        ):
            raise web.HTTPNotFound(text="no such sign-in, or it expired")
        if handoff.token is None:
            return None
        del self._pending[handoff_id]
        return handoff.token

    def _prune(self) -> None:
        now = self._clock.now()
        for key in [k for k, h in self._pending.items() if h.expires_at <= now]:
            del self._pending[key]

    @staticmethod
    def _hash(secret: str) -> str:
        return hashlib.sha256(secret.encode()).hexdigest()

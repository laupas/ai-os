import hashlib
import secrets
from datetime import timedelta

from aiohttp import web

from aios.common.clock import Clock
from aios.entities.users.web_session import WebSession
from aios.storage.collection import Collection
from aios.web.client_address import ClientAddress
from aios.web.public_address import PublicAddress

COOKIE = "__Host-aios_session"
"""Over https: `__Host-` makes the browser refuse it unless it is Secure, has
`Path=/` and no `Domain`, so a site on a sibling host (another service under the
same domain) can neither set nor overwrite it."""
PLAIN_COOKIE = "aios_session"
"""Over plain http (a console on localhost), where `__Host-` cannot be had."""
CURRENT = web.RequestKey("aios.session", str)
"""The session id of the request, once `SessionIdentity` recognised it."""
TOUCH_EVERY = timedelta(minutes=5)
PUBLIC_ID = 16


class WebSessions:
    """The browsers signed in with the console's own login, kept on the server so
    each can be ended: signing out ends this one, an administrator or the user can
    end any or all of theirs, and a new password or a deleted user ends them too.
    Only the console's browsers: everything else that signs in sends a token
    (`ApiTokens`).

    The cookie holds a random token; only its hash is stored. A session ends at
    `expires_at`, after `idle_minutes` without a request, when its mode is no longer
    the login in use, or when its stamp no longer holds."""

    def __init__(
        self,
        sessions: Collection[WebSession],
        clock: Clock,
        address: ClientAddress | None = None,
        public: PublicAddress | None = None,
    ) -> None:
        self._sessions = sessions
        self._clock = clock
        self._client = address or ClientAddress([])
        self._public = public or PublicAddress(None)

    async def issue(
        self,
        user_id: str,
        mode: str,
        stamp: str,
        days: float,
        request: web.Request | None = None,
        idle_minutes: int | None = None,
    ) -> str:
        await self._prune()
        token = secrets.token_urlsafe(32)
        now = self._clock.now()
        await self._sessions.put(
            WebSession(
                id=self._hash(token),
                user_id=user_id,
                mode=mode,
                stamp=stamp,
                created_at=now,
                expires_at=now + timedelta(days=days),
                last_seen_at=now,
                idle_minutes=idle_minutes,
                user_agent=(request.headers.get("User-Agent", "")[:300] if request else ""),
                address=self._client.of(request) if request else "",
            )
        )
        return token

    def read(self, token: str | None) -> WebSession | None:
        """The live session `token` names; None for anything else."""
        if not token:
            return None
        session = self._sessions.get(self._hash(token))
        return session if session is not None and self._alive(session) else None

    def current(self, request: web.Request) -> WebSession | None:
        """The live session `SessionIdentity` recognised for `request`, if any."""
        session_id = request.get(CURRENT)
        session = self._sessions.get(session_id) if session_id else None
        return session if session is not None and self._alive(session) else None

    async def touch(self, session: WebSession) -> None:
        """Notes a request, at most every few minutes, for the idle limit and the list."""
        now = self._clock.now()
        if now - session.last_seen_at >= TOUCH_EVERY:
            await self._sessions.put(session.model_copy(update={"last_seen_at": now}))

    def of_user(self, user_id: str) -> list[WebSession]:
        return sorted(
            (s for s in self._sessions.all() if s.user_id == user_id and self._alive(s)),
            key=lambda s: s.last_seen_at,
            reverse=True,
        )

    async def end(self, token: str | None) -> None:
        if token:
            await self._sessions.delete(self._hash(token))

    async def end_one(self, public_id: str, user_id: str) -> bool:
        """Ends `user_id`'s session with this public id; False if there is none."""
        found = next((s for s in self.of_user(user_id) if self.public_id(s) == public_id), None)
        if found is None:
            return False
        await self._sessions.delete(found.id)
        return True

    async def end_all(self, user_id: str, keep: str | None = None) -> int:
        """Ends every session of `user_id` but `keep` (a session id); returns how many."""
        ended = [s for s in self._sessions.all() if s.user_id == user_id and s.id != keep]
        for session in ended:
            await self._sessions.delete(session.id)
        return len(ended)

    @staticmethod
    def public_id(session: WebSession) -> str:
        """What the console shows and sends back: part of the hash, never the token."""
        return session.id[:PUBLIC_ID]

    def token_of(self, request: web.Request) -> str | None:
        """The session token of the request's cookie. Over https only the `__Host-`
        cookie counts, or a sibling host could plant a session of its choosing
        under the plain name."""
        if self._public.secure(request):
            return request.cookies.get(COOKIE)
        return request.cookies.get(PLAIN_COOKIE)

    @staticmethod
    def set_cookie(response: web.Response, token: str, days: int, secure: bool) -> None:
        response.set_cookie(
            COOKIE if secure else PLAIN_COOKIE,
            token,
            max_age=days * 86400,
            path="/",
            httponly=True,
            samesite="Lax",
            secure=secure,
        )

    @staticmethod
    def clear_cookie(response: web.Response) -> None:
        response.del_cookie(COOKIE, path="/", secure=True)
        response.del_cookie(PLAIN_COOKIE, path="/")

    def _alive(self, session: WebSession) -> bool:
        if session.embed is not None:
            return False
        now = self._clock.now()
        if session.expires_at <= now:
            return False
        idle = session.idle_minutes
        return idle is None or now - session.last_seen_at < timedelta(minutes=idle)

    async def _prune(self) -> None:
        for session in self._sessions.all():
            if not self._alive(session):
                await self._sessions.delete(session.id)

    @staticmethod
    def _hash(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

from collections.abc import Callable
from datetime import timedelta

from aiohttp import web

from aios.common.clock import Clock
from aios.entities.tokens.api_token import ApiToken
from aios.entities.tokens.token_kind import TokenKind
from aios.storage.collection import Collection
from aios.tokens.token_format import TokenFormat
from aios.web.client_address import ClientAddress

CURRENT_TOKEN = web.RequestKey("aios.token", ApiToken)
"""The token a request came with, once a route or `EmbedAuth` recognised it."""
TOUCH_EVERY = timedelta(minutes=5)
PUBLIC_ID = 16


class ApiTokens:
    """Every token that is not the console's cookie, in one place: made here,
    recognised here, ended here. The console's browsers have `WebSessions`; a
    program, a runner and an embedded chat's frame have a token from this.

    A token is read only for the kind it was made for (`TokenFormat` puts the kind
    into the token), and only while it lives: until `expires_at`, and no longer
    than `idle_minutes` without a request. Whatever it is bound to (`subject`, a
    login's `stamp`) is for the caller to check, since only the caller knows what
    the request is for."""

    def __init__(
        self,
        tokens: Collection[ApiToken],
        clock: Clock,
        address: ClientAddress | None = None,
    ) -> None:
        self._tokens = tokens
        self._clock = clock
        self._client = address or ClientAddress([])

    async def issue(
        self,
        kind: TokenKind,
        *,
        user_id: str | None = None,
        subject: str | None = None,
        name: str = "",
        mode: str = "",
        stamp: str = "",
        lifetime: timedelta | None = None,
        idle_minutes: int | None = None,
        read_only: bool = False,
        created_by: str | None = None,
        request: web.Request | None = None,
    ) -> tuple[ApiToken, str]:
        """A new token and the token itself, which is shown once and kept nowhere."""
        await self._prune()
        token = TokenFormat.new(kind)
        now = self._clock.now()
        entity = ApiToken(
            id=TokenFormat.hash(token),
            kind=kind,
            name=name,
            user_id=user_id,
            subject=subject,
            mode=mode,
            stamp=stamp,
            created_by=created_by,
            created_at=now,
            expires_at=now + lifetime if lifetime is not None else None,
            idle_minutes=idle_minutes,
            read_only=read_only,
            user_agent=(request.headers.get("User-Agent", "")[:300] if request else ""),
            address=self._client.of(request) if request else "",
        )
        await self._tokens.put(entity)
        return entity, token

    def read(self, token: str | None, kind: TokenKind) -> ApiToken | None:
        """The live token of `kind` that `token` is; None for anything else."""
        if not token or TokenFormat.kind_of(token) is not kind:
            return None
        entity = self._tokens.get(TokenFormat.hash(token))
        if entity is None or entity.kind is not kind or not self._alive(entity):
            return None
        return entity

    async def touch(self, token: ApiToken, request: web.Request | None = None) -> None:
        """Notes a use, at most every few minutes, for the idle limit and the list."""
        now = self._clock.now()
        if token.last_used_at is None or now - token.last_used_at >= TOUCH_EVERY:
            update: dict[str, object] = {"last_used_at": now}
            if request is not None:
                update["last_used_from"] = self._client.of(request)
            await self._tokens.put(token.model_copy(update=update))

    async def end(self, token: str | None) -> None:
        """Ends the token that `token` is, whatever its kind."""
        if token:
            await self._tokens.delete(TokenFormat.hash(token))

    async def revoke(self, token_id: str) -> None:
        await self._tokens.delete(token_id)

    async def revoke_where(self, predicate: Callable[[ApiToken], bool]) -> int:
        """Ends every token `predicate` picks; returns how many."""
        ended = self._tokens.filter(predicate)
        for token in ended:
            await self._tokens.delete(token.id)
        return len(ended)

    async def revoke_subject(self, kind: TokenKind, subject: str) -> int:
        """Ends the tokens of what was deleted or given a new token."""
        return await self.revoke_where(lambda t: t.kind is kind and t.subject == subject)

    def of_user(self, user_id: str) -> list[ApiToken]:
        """A user's live tokens, the last used first."""
        return sorted(
            (t for t in self._tokens.all() if t.user_id == user_id and self._alive(t)),
            key=lambda t: t.last_used_at or t.created_at,
            reverse=True,
        )

    def all_live(self) -> list[ApiToken]:
        return [t for t in self._tokens.all() if self._alive(t)]

    def of_subject(self, kind: TokenKind, subject: str) -> list[ApiToken]:
        return [
            t
            for t in self._tokens.all()
            if t.kind is kind and t.subject == subject and self._alive(t)
        ]

    async def end_one(self, public_id: str, user_id: str) -> bool:
        """Ends `user_id`'s token with this public id; False if there is none."""
        found = next((t for t in self.of_user(user_id) if self.public_id(t) == public_id), None)
        if found is None:
            return False
        await self._tokens.delete(found.id)
        return True

    async def keep_newest(self, kind: TokenKind, subject: str, mode: str, count: int) -> None:
        """Ends the least recently used tokens of `subject` in `mode` beyond `count`,
        so tokens nobody signed in for (an anonymous embed's visitors) cannot grow
        the store without end."""
        mine = [
            t
            for t in self._tokens.all()
            if t.kind is kind and t.subject == subject and t.mode == mode
        ]
        mine.sort(key=lambda t: t.last_used_at or t.created_at, reverse=True)
        for token in mine[count:]:
            await self._tokens.delete(token.id)

    @staticmethod
    def public_id(token: ApiToken) -> str:
        """What the console shows and sends back: part of the hash, never the token."""
        return token.id[:PUBLIC_ID]

    @staticmethod
    def bearer_of(request: web.Request) -> str | None:
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        if scheme.lower() != "bearer":
            return None
        return token.strip() or None

    def _alive(self, token: ApiToken) -> bool:
        now = self._clock.now()
        if token.expires_at is not None and token.expires_at <= now:
            return False
        idle = token.idle_minutes
        last = token.last_used_at or token.created_at
        return idle is None or now - last < timedelta(minutes=idle)

    async def _prune(self) -> None:
        for token in self._tokens.all():
            if not self._alive(token):
                await self._tokens.delete(token.id)

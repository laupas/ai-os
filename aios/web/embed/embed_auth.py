import re

from aiohttp import web

from aios.entities.embeds.embed import Embed
from aios.entities.tokens.api_token import ApiToken
from aios.entities.tokens.token_kind import TokenKind
from aios.entities.users.channel_account import ChannelAccount
from aios.tokens.api_tokens import CURRENT_TOKEN, ApiTokens
from aios.users.authorizer import Authorizer
from aios.web.embed.embed_access import EmbedAccess
from aios.web.embed.guest_accounts import GuestAccounts
from aios.web.login.console_logins import ConsoleLogins
from aios.web.login.console_users import ConsoleUsers
from aios.web.web_caller import WebCaller

PREFIX = "/embed/"
# What a frame needs before it is signed in: its page, its title, and the handoff.
OPEN = re.compile(r"^/embed/[a-z0-9-]+(/info|/guest|/handoffs(/[A-Za-z0-9_-]+)?)?/?$")
EMBED_ID = re.compile(r"^/embed/([a-z0-9-]+)(/|$)")
GUEST_MODE = "embed-guest"
"""The mode of an anonymous visitor's token: made without any login."""


class EmbedAuth:
    """Decides who a request of an embedded chat (`/embed/<id>/…`) is from: the
    user of the live token (`TokenKind.EMBED`) its `Authorization: Bearer` names, if
    that token was made for this very embed by a login still offered, its stamp still
    holds, and the user may use the embed (`EmbedAccess`).

    No cookie is read, so a page on another site cannot make the browser send one,
    and these routes need no CSRF header. The caller comes in on their web account,
    as in the console. A token of `GUEST_MODE` is an anonymous visitor of an
    anonymous embed: its guest user, on the account `embed:<id>`."""

    def __init__(
        self,
        tokens: ApiTokens,
        login: ConsoleLogins,
        users: ConsoleUsers,
        access: EmbedAccess,
        authorizer: Authorizer,
    ) -> None:
        self._tokens = tokens
        self._login = login
        self._users = users
        self._access = access
        self._authorizer = authorizer

    @staticmethod
    def handles(path: str) -> bool:
        return path.startswith(PREFIX)

    @staticmethod
    def is_open(path: str) -> bool:
        return OPEN.match(path) is not None

    async def caller(self, request: web.Request) -> WebCaller | None:
        match = EMBED_ID.match(request.path)
        session = self._tokens.read(ApiTokens.bearer_of(request), TokenKind.EMBED)
        if match is None or session is None or session.subject != match.group(1):
            return None
        embed = self._access.find(session.subject)
        if embed is None:
            return None
        if session.mode == GUEST_MODE:
            return await self._guest(request, session, embed)
        if embed.anonymous or session.user_id is None:
            return None
        user = self._users.get(session.user_id)
        if user is None or not self._login.holds(session.mode or "", session.stamp or "", user):
            return None
        if self._access.refusal(user, embed) is not None:
            return None
        address = ConsoleUsers.address_of(user)
        if address is None:
            return None
        await self._tokens.touch(session, request)
        request[CURRENT_TOKEN] = session
        return WebCaller(
            user=user,
            account=ChannelAccount(channel="web", address=address),
            permissions=self._authorizer.permissions_of(user),
        )

    async def _guest(
        self, request: web.Request, session: ApiToken, embed: Embed
    ) -> WebCaller | None:
        """An anonymous visitor: the embed's guest user, as long as the embed is
        anonymous, that user is still its guest and may still be one."""
        guest = self._access.guest(embed)
        if guest is None or session.user_id != guest.id:
            return None
        await self._tokens.touch(session, request)
        request[CURRENT_TOKEN] = session
        return WebCaller(
            user=guest,
            account=GuestAccounts.account(embed),
            permissions=self._authorizer.permissions_of(guest),
        )

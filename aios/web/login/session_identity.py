from aiohttp import web

from aios.web.login.console_logins import ConsoleLogins
from aios.web.login.console_users import ConsoleUsers
from aios.web.login.web_sessions import CURRENT, WebSessions
from aios.web.web_identity import WebIdentity


class SessionIdentity(WebIdentity):
    """The user a live session of the console's own login names, while it was made
    by a login still offered and its stamp still holds."""

    def __init__(self, sessions: WebSessions, login: ConsoleLogins, users: ConsoleUsers) -> None:
        self._sessions = sessions
        self._login = login
        self._users = users

    async def email_of(self, request: web.Request) -> str | None:
        session = self._sessions.read(self._sessions.token_of(request))
        if session is None:
            return None
        user = self._users.get(session.user_id)
        if user is None or not self._login.holds(session.mode, session.stamp, user):
            return None
        await self._sessions.touch(session)
        request[CURRENT] = session.id
        return ConsoleUsers.address_of(user)

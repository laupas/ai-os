from typing import Any

from aios.entities.users.user import User
from aios.web.login.login_refused import LoginRefused
from aios.web.login.redirect_login import RedirectLogin
from aios.web.login.web_login import WebLogin


class ConsoleLogins:
    """The console's own logins in use, side by side (`web.auth.logins`), or the one
    `pick` alone. Each session and embedded chat's token remembers the login it was
    made with, and counts only while that login is still offered and its stamp
    still holds."""

    def __init__(self, logins: list[WebLogin]) -> None:
        if not logins:
            raise ValueError("no login to offer")
        self._logins = {login.mode: login for login in logins}

    @property
    def modes(self) -> list[str]:
        return list(self._logins)

    def get(self, mode: str | None) -> WebLogin:
        """The login `mode` names; without one, the only login there is."""
        if mode is None and len(self._logins) == 1:
            return next(iter(self._logins.values()))
        login = self._logins.get(mode or "")
        if login is None:
            raise LoginRefused("this way of signing in is not offered here")
        return login

    def redirect(self) -> RedirectLogin | None:
        """The single sign-on, if offered."""
        return next((x for x in self._logins.values() if isinstance(x, RedirectLogin)), None)

    def holds(self, mode: str, stamp: str, user: User) -> bool:
        """Whether a session made with `mode` and `stamp` still signs `user` in."""
        login = self._logins.get(mode)
        return login is not None and stamp == login.stamp(user)

    def stamp(self, mode: str, user: User) -> str:
        return self.get(mode).stamp(user)

    def page(self) -> dict[str, Any]:
        """What the login page shows: each login with its own part, in order."""
        return {
            "mode": self.modes[0],
            "logins": [{"mode": m, **login.page()} for m, login in self._logins.items()],
        }

    def refusal(self, user: User) -> str | None:
        """None when `user` can sign in some way offered; else why not, per way."""
        reasons = []
        for mode, login in self._logins.items():
            reason = login.refusal(user)
            if reason is None:
                return None
            reasons.append(reason if len(self._logins) == 1 else f"{mode}: {reason}")
        return "; ".join(reasons)

    async def problem(self) -> str | None:
        """Why one of the logins would not work for anyone, or None."""
        for login in self._logins.values():
            reason = await login.problem()
            if reason:
                return reason
        return None

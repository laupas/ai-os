from typing import Any

from aios.config.password_settings import PasswordSettings
from aios.config.web_auth_config import WebAuthConfig
from aios.entities.users.user import User
from aios.web.login.console_users import ConsoleUsers
from aios.web.login.login_refused import LoginRefused
from aios.web.login.login_request import LoginRequest
from aios.web.login.login_throttle import LoginThrottle
from aios.web.login.second_step import BLOCKED, SecondStep
from aios.web.login.web_login import WebLogin
from aios.web.login.web_passwords import WebPasswords

WRONG = "wrong name or password"


class PasswordLogin(WebLogin):
    """A name (the web address, the user's name or an alias) and the password set
    for that user in the console, then, unless `second_factor` is `none`, a code
    (`SecondStep`). A changed password ends the user's sessions.

    Wrong passwords and wrong codes count together (`LoginThrottle`, shared with
    `SecondStep`), and a right password alone does not clear them while a second
    step is due."""

    mode = "password"

    def __init__(
        self,
        users: ConsoleUsers,
        passwords: WebPasswords,
        throttle: LoginThrottle,
        second: SecondStep,
        settings: PasswordSettings | None = None,
    ) -> None:
        self._users = users
        self._passwords = passwords
        self._throttle = throttle
        self._second = second
        self._settings = settings or PasswordSettings()

    def configured(self, auth: WebAuthConfig) -> "PasswordLogin":
        return PasswordLogin(
            self._users, self._passwords, self._throttle, self._second, auth.password
        )

    def page(self) -> dict[str, Any]:
        return {"second_factor": self._settings.second_factor}

    async def sign_in(self, request: LoginRequest) -> User:
        if request.ticket:
            return await self._second.finish(request, self.mode, self._users.get)
        name = (request.username or "").strip()
        if not name or not request.password:
            raise LoginRefused(WRONG)
        user = self._users.named(name)
        # Per user, however they are named (address, name, alias), else per name.
        key = f"user:{user.id}" if user else name
        if self._throttle.blocked(key):
            raise LoginRefused(BLOCKED)
        # Counted before the slow check, so attempts sent at once count each.
        self._throttle.failed(key)
        ok = await self._passwords.verify(user.id if user else None, request.password)
        if user is None or not ok:
            raise LoginRefused(WRONG)
        if self._settings.second_factor == "none":
            self._throttle.succeeded(key)
            return user
        raise self._second.ask(user, self.mode, self._settings.second_factor)

    def stamp(self, user: User) -> str:
        return self._passwords.stamp(user.id)

    def refusal(self, user: User) -> str | None:
        if not self._users.may_sign_in(user):
            return "you have no web account"
        if not self._passwords.has(user.id):
            return "you have no password yet: set one under Settings → People first"
        return None

from typing import Any

from aios.entities.users.user import User
from aios.web.login.console_users import ConsoleUsers
from aios.web.login.login_pending import LoginPending
from aios.web.login.login_refused import LoginRefused
from aios.web.login.login_request import LoginRequest
from aios.web.login.passkey_party import PasskeyParty
from aios.web.login.web_login import WebLogin
from aios.web.login.web_passkeys import WebPasskeys

NOT_HERE = "this passkey does not sign anyone in here"


class PasskeyLogin(WebLogin):
    """A passkey the user added under their name in the console. The login page
    asks for a challenge, the browser lets the user pick a passkey and confirm it
    (biometrics or a PIN), and the answer signs them in. Device and confirmation
    are two factors already, so no second step follows. Removing a passkey ends
    the sessions passkeys made."""

    mode = "passkey"

    def __init__(self, users: ConsoleUsers, passkeys: WebPasskeys, public_url: str | None) -> None:
        self._users = users
        self._passkeys = passkeys
        self._party = PasskeyParty.of(public_url)

    def page(self) -> dict[str, Any]:
        return {}

    async def sign_in(self, request: LoginRequest) -> User:
        if self._party is None:
            raise LoginRefused("passkeys need web.public_url")
        if not request.credential:
            ticket, options = self._passkeys.authentication_options(self._party)
            raise LoginPending("confirm with your passkey", {"ticket": ticket, "options": options})
        user_id = await self._passkeys.authenticate(
            self._party, request.ticket or "", request.credential
        )
        user = self._users.get(user_id) if user_id else None
        if user is None or not self._users.may_sign_in(user):
            raise LoginRefused(NOT_HERE)
        return user

    def stamp(self, user: User) -> str:
        return self._passkeys.stamp(user.id)

    def refusal(self, user: User) -> str | None:
        if not self._users.may_sign_in(user):
            return "you have no web account"
        if not self._passkeys.has(user.id):
            return "you have no passkey yet: add one under your name in the menu first"
        return None

    async def problem(self) -> str | None:
        return None if self._party else "passkeys need web.public_url (an https address)"

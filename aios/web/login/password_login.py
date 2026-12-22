import logging
from typing import Any

from aios.config.password_settings import PasswordSettings
from aios.config.web_auth_config import WebAuthConfig
from aios.entities.users.user import User
from aios.web.login.code_messenger import CodeMessenger
from aios.web.login.console_users import ConsoleUsers
from aios.web.login.login_pending import LoginPending
from aios.web.login.login_refused import LoginRefused
from aios.web.login.login_request import LoginRequest
from aios.web.login.login_throttle import LoginThrottle
from aios.web.login.password_ticket import PasswordTicket
from aios.web.login.password_tickets import PasswordTickets
from aios.web.login.qr_code import QrCode
from aios.web.login.sign_in_codes import SignInCodes
from aios.web.login.totp import Totp
from aios.web.login.web_login import WebLogin
from aios.web.login.web_passwords import WebPasswords
from aios.web.login.web_totps import WebTotps

log = logging.getLogger(__name__)

WRONG = "wrong name or password"
BLOCKED = "too many failed attempts; try again in a few minutes"
TEXT = (
    "Your ai-os sign-in code: {code}\n"
    "It expires in 10 minutes. If you did not just sign in with your password, "
    "change it: someone else knows it."
)


class PasswordLogin(WebLogin):
    """A name (the web address, the user's name or an alias) and the password set
    for that user in the console, then, unless `second_factor` is `none`, a code:
    from the user's authenticator app, one of its recovery codes, or (with
    `totp_or_chat`) one ai-os sends to their chat. Someone with no app and no chat
    to reach (or with `totp`, no app) sets the app up in that step, and is shown its
    recovery codes once. A changed password ends the user's sessions.

    Failures of either step count against the user together (`LoginThrottle`), and
    only a whole sign-in clears them, so a known password does not buy endless
    guesses at the code."""

    mode = "password"

    def __init__(
        self,
        users: ConsoleUsers,
        passwords: WebPasswords,
        throttle: LoginThrottle,
        totps: WebTotps,
        tickets: PasswordTickets,
        codes: SignInCodes,
        messenger: CodeMessenger,
        settings: PasswordSettings | None = None,
    ) -> None:
        self._users = users
        self._passwords = passwords
        self._throttle = throttle
        self._totps = totps
        self._tickets = tickets
        self._codes = codes
        self._messenger = messenger
        self._settings = settings or PasswordSettings()

    def configured(self, auth: WebAuthConfig) -> "PasswordLogin":
        return PasswordLogin(
            self._users,
            self._passwords,
            self._throttle,
            self._totps,
            self._tickets,
            self._codes,
            self._messenger,
            auth.password,
        )

    def page(self) -> dict[str, Any]:
        return {"second_factor": self._settings.second_factor}

    async def sign_in(self, request: LoginRequest) -> User:
        if request.ticket:
            return await self._second_step(request)
        name = (request.username or "").strip()
        if not name or not request.password:
            raise LoginRefused(WRONG)
        user = self._users.named(name)
        # Per user, however they are named (address, name, alias), else per name.
        key = self._key(user, name)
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
        raise self._ask(user)

    def stamp(self, user: User) -> str:
        return self._passwords.stamp(user.id)

    def refusal(self, user: User) -> str | None:
        if not self._users.may_sign_in(user):
            return "you have no web account"
        if not self._passwords.has(user.id):
            return "you have no password yet: set one under Settings → People first"
        return None

    def methods(self, user: User) -> list[str]:
        """The second steps `user` can take now."""
        found = ["totp", "recovery"] if self._totps.has(user.id) else []
        if self._settings.second_factor == "totp_or_chat" and self._messenger.reachable(user):
            found.append("chat")
        return found

    def _ask(self, user: User) -> LoginPending:
        methods = self.methods(user)
        if methods:
            ticket = self._tickets.new(user.id)
            return LoginPending(
                "enter a code to finish signing in", {"ticket": ticket.id, "methods": methods}
            )
        secret = Totp.new_secret()
        ticket = self._tickets.new(user.id, secret)
        uri = Totp.uri(secret, ConsoleUsers.address_of(user) or user.name)
        return LoginPending(
            "set up an authenticator app, then enter the code it shows",
            {
                "ticket": ticket.id,
                "methods": ["enroll"],
                "enroll": {"secret": secret, "uri": uri, "qr": QrCode.data_uri(uri)},
            },
        )

    async def _second_step(self, request: LoginRequest) -> User:
        ticket = self._tickets.get(request.ticket or "")
        user = self._users.get(ticket.user_id) if ticket else None
        if ticket is None or user is None:
            raise LoginRefused("the sign-in expired; start again")
        key = self._key(user, "")
        if self._throttle.blocked(key):
            self._tickets.drop(ticket)
            raise LoginRefused(BLOCKED)
        method = request.method or ""
        if ticket.enrolled:
            # The app was just set up and the recovery codes shown: nothing more to check.
            return self._done(ticket, user, key)
        allowed = ["enroll"] if ticket.enroll_secret else self.methods(user)
        if method not in allowed:
            raise LoginRefused("that way of finishing the sign-in is not offered")
        code = (request.code or "").strip()
        if method == "chat" and not code:
            await self._send(user)
            raise LoginPending(
                "if your chat can be reached, a code is on its way",
                {"ticket": ticket.id, "methods": allowed, "sent": True},
            )
        if method == "enroll":
            recovery = await self._totps.enroll(user.id, ticket.enroll_secret or "", code)
            if recovery is not None:
                self._tickets.enrolled(ticket)
                log.info("web: %s set up an authenticator app while signing in", user.name)
                raise LoginPending(
                    "keep these recovery codes somewhere safe: each signs you in once "
                    "without the app",
                    {"ticket": ticket.id, "methods": ["done"], "recovery_codes": recovery},
                )
            ok = False
        elif method == "totp":
            ok = await self._totps.verify(user.id, code)
        elif method == "recovery":
            ok = await self._totps.use_recovery(user.id, code)
            if ok:
                log.warning("web: %s signed in with a recovery code", user.name)
        else:
            ok = self._codes.use(user.id, code)
        if not ok:
            self._throttle.failed(key)
            self._tickets.failed(ticket)
            raise LoginRefused("wrong or expired code")
        return self._done(ticket, user, key)

    def _done(self, ticket: PasswordTicket, user: User, key: str) -> User:
        self._tickets.drop(ticket)
        self._throttle.succeeded(key)
        return user

    async def _send(self, user: User) -> None:
        if not self._codes.may_send(user.id):
            return
        code = self._codes.new(user.id)
        via = await self._messenger.send(user, TEXT.format(code=code))
        if via is None:
            log.warning("web: no chat account reaches %s for a second-step code", user.name)

    @staticmethod
    def _key(user: User | None, name: str) -> str:
        return f"user:{user.id}" if user else name

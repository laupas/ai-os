import logging
from collections.abc import Callable
from typing import Any

from aios.entities.users.user import User
from aios.web.login.code_messenger import CodeMessenger
from aios.web.login.console_users import ConsoleUsers
from aios.web.login.login_pending import LoginPending
from aios.web.login.login_refused import LoginRefused
from aios.web.login.login_request import LoginRequest
from aios.web.login.login_throttle import LoginThrottle
from aios.web.login.qr_code import QrCode
from aios.web.login.second_step_ticket import SecondStepTicket
from aios.web.login.second_step_tickets import SecondStepTickets
from aios.web.login.sign_in_codes import SignInCodes
from aios.web.login.totp import Totp
from aios.web.login.web_totps import WebTotps

log = logging.getLogger(__name__)

BLOCKED = "too many failed attempts; try again in a few minutes"
TEXT = (
    "Your ai-os sign-in code: {code}\n"
    "It expires in 10 minutes. If you did not just start signing in, tell an "
    "administrator: someone else got past the first step as you."
)


class SecondStep:
    """The code after a first step (a password, a single sign-on), for the logins
    whose `second_factor` asks for one: from the user's authenticator app, one of
    its recovery codes, or (with `totp_or_chat`) one ai-os sends to their chat.
    Someone with no app and no chat to reach (or with `totp`, no app) sets the app
    up in that step and is shown its recovery codes once.

    The first step hands over a ticket (`ask`); `finish` takes it with a code.
    Failures count against the user in the login's throttle, and only a whole
    sign-in clears it, so a passed first step does not buy endless guesses."""

    def __init__(
        self,
        totps: WebTotps,
        tickets: SecondStepTickets,
        codes: SignInCodes,
        messenger: CodeMessenger,
        throttle: LoginThrottle,
    ) -> None:
        self._totps = totps
        self._tickets = tickets
        self._codes = codes
        self._messenger = messenger
        self._throttle = throttle

    def methods(self, user: User, factor: str) -> list[str]:
        """The second steps `user` can take now under `factor`."""
        found = ["totp", "recovery"] if self._totps.has(user.id) else []
        if factor == "totp_or_chat" and self._messenger.reachable(user):
            found.append("chat")
        return found

    def ask(self, user: User, mode: str, factor: str) -> LoginPending:
        """The answer to a passed first step: a ticket and what may finish it."""
        methods = self.methods(user, factor)
        if methods:
            shown: dict[str, Any] = {"methods": methods}
            ticket = self._tickets.new(user.id, mode, factor, shown)
            return LoginPending("enter a code to finish signing in", {"ticket": ticket.id, **shown})
        secret = Totp.new_secret()
        uri = Totp.uri(secret, ConsoleUsers.address_of(user) or user.name)
        shown = {
            "methods": ["enroll"],
            "enroll": {"secret": secret, "uri": uri, "qr": QrCode.data_uri(uri)},
        }
        ticket = self._tickets.new(user.id, mode, factor, shown, secret)
        return LoginPending(
            "set up an authenticator app, then enter the code it shows",
            {"ticket": ticket.id, **shown},
        )

    async def finish(
        self, request: LoginRequest, mode: str, user_of: Callable[[str], User | None]
    ) -> User:
        """The user once the ticket's step is passed; `LoginPending` for another
        step, `LoginRefused` otherwise. `user_of` finds a user by id. Method
        `status` repeats what the step asks, e.g. after a redirect."""
        ticket = self._tickets.get(request.ticket or "")
        user = user_of(ticket.user_id) if ticket and ticket.mode == mode else None
        if ticket is None or user is None:
            raise LoginRefused("the sign-in expired; start again")
        key = f"user:{user.id}"
        if self._throttle.blocked(key):
            self._tickets.drop(ticket)
            raise LoginRefused(BLOCKED)
        method = request.method or ""
        if ticket.enrolled:
            # The app was just set up and the recovery codes shown: nothing more to check.
            return self._done(ticket, user, key)
        if method == "status":
            raise LoginPending("finish signing in", {"ticket": ticket.id, **ticket.shown})
        allowed = ["enroll"] if ticket.enroll_secret else self.methods(user, ticket.factor)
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

    def _done(self, ticket: SecondStepTicket, user: User, key: str) -> User:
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

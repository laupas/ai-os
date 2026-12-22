import secrets
from datetime import timedelta

from aios.common.clock import Clock
from aios.web.login.password_ticket import PasswordTicket

MAX_PENDING = 1000


class PasswordTickets:
    """Password sign-ins waiting for their second step, kept in memory: a restart
    only means signing in again. A ticket lives minutes and dies after `tries`
    wrong codes."""

    def __init__(
        self, clock: Clock, lifetime: timedelta = timedelta(minutes=10), tries: int = 5
    ) -> None:
        self._clock = clock
        self._lifetime = lifetime
        self._tries = tries
        self._tickets: dict[str, PasswordTicket] = {}

    def new(self, user_id: str, enroll_secret: str | None = None) -> PasswordTicket:
        self._prune()
        if len(self._tickets) >= MAX_PENDING:
            self._tickets.pop(next(iter(self._tickets)))
        ticket = PasswordTicket(
            id=secrets.token_urlsafe(24),
            user_id=user_id,
            expires=self._clock.now() + self._lifetime,
            enroll_secret=enroll_secret,
        )
        self._tickets[ticket.id] = ticket
        return ticket

    def get(self, ticket_id: str) -> PasswordTicket | None:
        self._prune()
        return self._tickets.get(ticket_id)

    def enrolled(self, ticket: PasswordTicket) -> None:
        self._tickets[ticket.id] = ticket.model_copy(
            update={"enrolled": True, "enroll_secret": None}
        )

    def failed(self, ticket: PasswordTicket) -> None:
        tries = ticket.tries + 1
        if tries >= self._tries:
            self._tickets.pop(ticket.id, None)
        else:
            self._tickets[ticket.id] = ticket.model_copy(update={"tries": tries})

    def drop(self, ticket: PasswordTicket) -> None:
        self._tickets.pop(ticket.id, None)

    def _prune(self) -> None:
        now = self._clock.now()
        for key in [k for k, t in self._tickets.items() if t.expires <= now]:
            del self._tickets[key]

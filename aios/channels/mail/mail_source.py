from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable

from aios.channels.mail.received_mail import ReceivedMail


class MailSource(ABC):
    """Where received mail comes from: Resend's inbound webhook today, a mailbox
    over IMAP perhaps later. Everything after it is the same."""

    @abstractmethod
    async def run(self, on_mail: Callable[[ReceivedMail], Awaitable[None]]) -> None:
        """Hands each mail to `on_mail` until cancelled. A mail `on_mail` fails on is
        logged and skipped, never retried in a loop."""

from abc import ABC, abstractmethod

from aios.channels.mail.received_mail import ReceivedMail


class MailReceiver(ABC):
    """What the mail channel hands each received mail to."""

    @abstractmethod
    async def receive(self, mail: ReceivedMail, release_of: str | None = None) -> None:
        """`release_of`: the held mail an administrator released, whose
        authentication result no longer decides; it is deleted once handled."""

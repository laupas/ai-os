import logging

from aios.channels.mail.mail_receiver import MailReceiver
from aios.channels.mail.received_mail import ReceivedMail

log = logging.getLogger(__name__)


class MailReceiverSlot(MailReceiver):
    """Stands in for the `MailInbox` until it is connected at start: channels are
    built before the gateway and the workflows, which the inbox hands mail to."""

    def __init__(self) -> None:
        self._target: MailReceiver | None = None

    def connect(self, target: MailReceiver) -> None:
        self._target = target

    async def receive(self, mail: ReceivedMail, release_of: str | None = None) -> None:
        if self._target is None:
            log.error("mail %s dropped: the mail inbox is not ready", mail.transport_id)
            return
        await self._target.receive(mail, release_of)

from aios.bootstrap.startup_step import StartupStep
from aios.channels.mail.mail_receiver import MailReceiver
from aios.channels.mail.mail_receiver_slot import MailReceiverSlot


class MailInboxBinding(StartupStep):
    """Connects the mail channel's stand-in to the inbox once both exist."""

    def __init__(self, slot: MailReceiverSlot, inbox: MailReceiver) -> None:
        self._slot = slot
        self._inbox = inbox

    async def run(self) -> None:
        self._slot.connect(self._inbox)

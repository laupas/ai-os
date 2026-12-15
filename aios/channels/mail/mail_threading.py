import hashlib

from aios.common.clock import Clock
from aios.common.id_generator import IdGenerator
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.mail.mail_direction import MailDirection
from aios.entities.mail.mail_record import MailRecord
from aios.storage.collection import Collection

THREAD_INDEX = "thread"
MAX_REFERENCES = 20


class MailThreading:
    """Which conversation a mail belongs to, by the Message-IDs it answers
    (In-Reply-To, References), and the headers a reply needs to stay in the
    recipient's thread.

    A conversation's mail binding is the user's address plus the Message-ID that
    started it. A reply only finds a conversation of its own sender's address, so
    a mail quoting someone else's thread starts a conversation of its own rather
    than joining theirs."""

    def __init__(self, records: Collection[MailRecord], clock: Clock, ids: IdGenerator) -> None:
        self._records = records
        self._clock = clock
        self._ids = ids

    def binding_for(self, address: str, message_id: str, refers_to: list[str]) -> ChannelBinding:
        for earlier in refers_to:
            record = self._records.get(self.key(earlier))
            if record is not None and record.address == address:
                return ChannelBinding(channel="mail", address=address, thread=record.thread)
        return ChannelBinding(channel="mail", address=address, thread=message_id)

    async def remember(
        self,
        binding: ChannelBinding,
        message_id: str,
        direction: MailDirection,
        subject: str = "",
        reply_to: str | None = None,
    ) -> None:
        await self._records.put(
            MailRecord(
                id=self.key(message_id),
                message_id=message_id,
                thread=binding.thread,
                address=binding.address,
                subject=subject,
                reply_to=reply_to,
                direction=direction,
                created_at=self._clock.now(),
            )
        )

    def seen(self, message_id: str) -> bool:
        return self._records.get(self.key(message_id)) is not None

    def history(self, binding: ChannelBinding) -> list[MailRecord]:
        """The thread's mails, oldest first."""
        if not self._records.has_index(THREAD_INDEX):
            self._records.index(THREAD_INDEX, lambda r: [f"{r.address}\x1f{r.thread}"])
        found = self._records.lookup(THREAD_INDEX, f"{binding.address}\x1f{binding.thread}")
        return sorted(found, key=lambda r: r.created_at)

    def subject(self, binding: ChannelBinding) -> str:
        records = self.history(binding)
        first = next((r.subject for r in records if r.subject), "")
        if not first:
            return "Message from ai-os"
        return first if first.lower().startswith("re:") else f"Re: {first}"

    def reply_headers(self, binding: ChannelBinding) -> dict[str, str]:
        records = self.history(binding)
        if not records:
            return {}
        references = [r.message_id for r in records][-MAX_REFERENCES:]
        return {"In-Reply-To": records[-1].message_id, "References": " ".join(references)}

    def new_message_id(self, domain: str) -> str:
        return f"<{self._ids.new_id()}.{self._ids.new_id()}@{domain}>"

    @staticmethod
    def key(message_id: str) -> str:
        return hashlib.sha256(message_id.strip().encode()).hexdigest()[:32]

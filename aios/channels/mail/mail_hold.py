import asyncio
import json
import logging
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path

from aios.channels.mail.parsed_mail import ParsedMail
from aios.channels.mail.received_mail import ReceivedMail
from aios.channels.owner_notice import OwnerNotice
from aios.common.clock import Clock
from aios.common.id_generator import IdGenerator
from aios.entities.mail.held_mail import HeldMail
from aios.entities.mail.hold_reason import HoldReason
from aios.storage.collection import Collection

log = logging.getLogger(__name__)


class MailHold:
    """Mail kept back for an administrator: an entry in `held-mails` and the
    message itself in `<data>/mail-held/<id>.eml` (with what the receiving
    server found beside it). Owners are told; the sender never is.

    Held mail older than `days` is deleted whenever mail is held or the channel
    starts."""

    def __init__(
        self,
        held: Collection[HeldMail],
        directory: Path,
        clock: Clock,
        ids: IdGenerator,
        notice: Callable[[], OwnerNotice] | None = None,
        days: Callable[[], int] = lambda: 14,
    ) -> None:
        self._held = held
        self._dir = directory
        self._clock = clock
        self._ids = ids
        self._notice = notice
        """Called when needed: the owners' notice goes through the channels, which
        are made from this very channel's type."""
        self._days = days

    async def hold(
        self, received: ReceivedMail, mail: ParsedMail | None, reason: HoldReason, detail: str
    ) -> HeldMail:
        entry = HeldMail(
            id=self._ids.new_id(),
            sender=(mail.sender or ", ".join(mail.senders)) if mail else "",
            recipient=", ".join(mail.recipients if mail else received.recipients)[:500],
            subject=(mail.subject if mail else "")[:300],
            reason=reason,
            detail=detail[:300],
            received_at=self._clock.now(),
        )
        await asyncio.to_thread(self._write, entry.id, received)
        await self._held.put(entry)
        log.info("mail from %s held: %s (%s)", entry.sender, reason, detail)
        if self._notice is not None:
            try:
                await self._notice().send(
                    f"✉️ A mail from {entry.sender or 'an unknown sender'} was held "
                    f"({reason.value}: {entry.detail}). Settings → Channels → Mail."
                )
            except Exception:
                log.exception("could not tell owners about held mail %s", entry.id)
        await self.prune()
        return entry

    def list(self) -> list[HeldMail]:
        return sorted(self._held.all(), key=lambda h: h.received_at, reverse=True)

    def get(self, held_id: str) -> HeldMail | None:
        return self._held.get(held_id)

    async def received(self, held_id: str) -> ReceivedMail | None:
        if self._held.get(held_id) is None:
            return None
        return await asyncio.to_thread(self._read, held_id)

    async def delete(self, held_id: str) -> bool:
        if self._held.get(held_id) is None:
            return False
        await self._held.delete(held_id)
        await asyncio.to_thread(self._remove, held_id)
        return True

    async def prune(self) -> None:
        oldest = self._clock.now() - timedelta(days=self._days())
        for entry in self._held.filter(lambda h: h.received_at < oldest):
            await self.delete(entry.id)

    def _write(self, held_id: str, received: ReceivedMail) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        (self._dir / f"{held_id}.eml").write_bytes(received.raw)
        meta = received.model_dump(mode="json", exclude={"raw"})
        (self._dir / f"{held_id}.json").write_text(json.dumps(meta))

    def _read(self, held_id: str) -> ReceivedMail | None:
        raw = self._dir / f"{held_id}.eml"
        if not raw.is_file():
            return None
        meta_file = self._dir / f"{held_id}.json"
        meta = json.loads(meta_file.read_text()) if meta_file.is_file() else {}
        return ReceivedMail.model_validate({**meta, "raw": raw.read_bytes()})

    def _remove(self, held_id: str) -> None:
        for suffix in (".eml", ".json"):
            (self._dir / f"{held_id}{suffix}").unlink(missing_ok=True)

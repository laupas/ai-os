import asyncio
import logging
from collections.abc import Awaitable, Callable

from aios.approvals.approval_answer_handler import ApprovalAnswerHandler
from aios.approvals.approval_presenter import ApprovalPresenter
from aios.channels.mail.held_mail_releases import HeldMailReleases
from aios.channels.mail.mail_approval_replies import MailApprovalReplies
from aios.channels.mail.mail_hold import MailHold
from aios.channels.mail.mail_outbox import MailOutbox
from aios.channels.mail.mail_receiver import MailReceiver
from aios.channels.mail.mail_source import MailSource
from aios.channels.message_channel import MessageChannel
from aios.conversations.artifact_presenter import ArtifactPresenter
from aios.conversations.inbound_handler import InboundHandler
from aios.entities.approvals.approval import Approval
from aios.entities.artifacts.artifact import Artifact
from aios.entities.conversations.channel_binding import ChannelBinding

log = logging.getLogger(__name__)


class MailChannel(MessageChannel, ApprovalPresenter, ArtifactPresenter):
    """Mail as a chat: a known user's mail opens or continues a conversation, and
    its answers go back by mail in the same thread. What happens to a received
    mail is the `MailInbox`'s (behind `receiver`); this runs the transport and
    sends.

    Not a `ThreadStarter`, so runs, notices and a workflow's questions never open
    a conversation by mail by themselves; and no progress is sent, one mail per
    step being noise. An approval arrives as a mail whose Reply-To carries a
    secret for it (`MailApprovalReplies`); a document an agent makes, as a mail
    with the file attached.

    Without `RESEND_WEBHOOK_SECRET` and `AIOS_MAIL_INBOUND_DOMAIN` nothing is
    received and `start` only waits, so sending works as before."""

    RETRY_SECONDS = (5, 30, 120, 600)

    def __init__(
        self,
        source: MailSource,
        receiver: MailReceiver,
        releases: HeldMailReleases,
        hold: MailHold,
        outbox: MailOutbox,
        approvals: MailApprovalReplies,
    ) -> None:
        self._source = source
        self._receiver = receiver
        self._releases = releases
        self._hold = hold
        self._outbox = outbox
        self._approvals = approvals

    @property
    def name(self) -> str:
        return "mail"

    async def start(self, inbound: InboundHandler, answers: ApprovalAnswerHandler) -> None:
        if not self._outbox.settings().inbound:
            log.info("mail: receiving is off (no RESEND_WEBHOOK_SECRET or inbound domain)")
            await asyncio.Event().wait()
        await self._hold.prune()
        log.info("mail: receiving at %s", self._outbox.settings().inbound_domain)
        await asyncio.gather(self._keep(self._receive), self._keep(self._release))

    async def _keep(self, loop: Callable[[], Awaitable[None]]) -> None:
        """Runs `loop` for ever: a failure is logged and it starts again later,
        since a channel that ends stops ai-os."""
        failures = 0
        while True:
            try:
                await loop()
            except asyncio.CancelledError:
                raise
            except Exception:
                wait = self.RETRY_SECONDS[min(failures, len(self.RETRY_SECONDS) - 1)]
                failures += 1
                log.exception("mail: receiving failed; again in %ss", wait)
                await asyncio.sleep(wait)

    async def _receive(self) -> None:
        await self._source.run(self._receiver.receive)

    async def _release(self) -> None:
        while True:
            held_id = await self._releases.take()
            mail = await self._hold.received(held_id)
            if mail is None:
                log.warning("held mail %s is gone; not released", held_id)
                continue
            try:
                await self._receiver.receive(mail, release_of=held_id)
            except Exception:
                log.exception("released mail %s could not be handled", held_id)

    async def send(self, binding: ChannelBinding, text: str) -> None:
        await self._outbox.reply(binding, text)

    async def present(self, approval: Approval) -> None:
        settings = self._outbox.settings()
        token = MailApprovalReplies.new_token()
        reply_to = settings.address(f"approve-{token}") if settings.inbound else None
        options = "\n".join(f"  {o}" for o in approval.options)
        how = (
            "Reply to this mail with exactly one of these answers, on a line of its own "
            "and nothing else:"
            if reply_to
            else "Answer in the console. The answers are:"
        )
        first = approval.question.strip().splitlines()[0][:120] if approval.question.strip() else ""
        sent = await self._outbox.reply(
            approval.binding,
            f"{approval.question}\n\n{how}\n{options}",
            reply_to=reply_to,
            subject=f"Approval needed: {first}",
        )
        if reply_to is None or not sent.ok:
            return
        if sent.message_id is None:
            log.warning(
                "approval %s: no Message-ID learnt; a mail reply cannot answer it", approval.id
            )
            return
        await self._approvals.issue(token, approval.id, approval.binding.address, sent.message_id)

    async def show_artifact(
        self, binding: ChannelBinding, artifact: Artifact, link: str | None
    ) -> None:
        text = f"📎 {artifact.title}" + (f"\n{link}" if link else "")
        await self._outbox.reply(binding, text, attachments=[(artifact.file_name, artifact.data)])

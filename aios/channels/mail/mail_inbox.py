import logging
from collections.abc import Callable

from aios.approvals.approval_answer_handler import ApprovalAnswerHandler
from aios.channels.mail.approval_reply_outcome import ApprovalReplyOutcome
from aios.channels.mail.mail_approval_replies import MailApprovalReplies
from aios.channels.mail.mail_attachment_sorter import MailAttachmentSorter
from aios.channels.mail.mail_hold import MailHold
from aios.channels.mail.mail_loop_guard import MailLoopGuard
from aios.channels.mail.mail_outbox import MailOutbox
from aios.channels.mail.mail_parser import MailParser
from aios.channels.mail.mail_receiver import MailReceiver
from aios.channels.mail.mail_router import MailRouter
from aios.channels.mail.mail_sender_check import MailSenderCheck
from aios.channels.mail.mail_threading import MailThreading
from aios.channels.mail.mail_turn_composer import MailTurnComposer
from aios.channels.mail.mail_workflow_starter import MailWorkflowStarter
from aios.channels.mail.parsed_mail import ParsedMail
from aios.channels.mail.received_mail import ReceivedMail
from aios.config.mail_config import MailConfig
from aios.config.unknown_senders import UnknownSenders
from aios.conversations.inbound_handler import InboundHandler
from aios.conversations.inbound_message import InboundMessage
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.mail.hold_reason import HoldReason
from aios.entities.mail.mail_direction import MailDirection
from aios.entities.mail.mail_route import MailRoute
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.user import User

log = logging.getLogger(__name__)

NOT_UNDERSTOOD = (
    "Your reply did not answer the question: reply to the approval mail with "
    "exactly one of the answers it names, on a line of its own and nothing else, or "
    "answer in the console."
)


class MailInbox(MailReceiver):
    """What happens to a received mail, in this order:

    1. it is read (`MailParser`); automatic mail and mail from ai-os itself is
       dropped (`MailLoopGuard`);
    2. a mail to an `approve-…` address is only ever an approval's answer
       (`MailApprovalReplies`), never a chat;
    3. a mail already seen (same Message-ID) is dropped;
    4. the sender is checked (`MailSenderCheck`) and a route chosen (`MailRouter`)
       by recipient and subject;
    5. a workflow route starts its workflow (`MailWorkflowStarter`); otherwise the
       mail is a message in its thread's conversation, answered by the route's
       agent (or the orchestrator), and the answer goes back by mail;
    6. anything not taken is held for an administrator or refused, as
       `mail.unknown_senders` says, and never answered.

    The agent gets what the sender wrote as the request and everything else of the
    mail fenced as data (`MailTurnComposer`); a mail never answers an approval the
    way a chat message may (`InboundMessage.answers_approvals`)."""

    def __init__(
        self,
        parser: MailParser,
        senders: MailSenderCheck,
        router: MailRouter,
        threading: MailThreading,
        composer: MailTurnComposer,
        approvals: MailApprovalReplies,
        hold: MailHold,
        outbox: MailOutbox,
        workflows: MailWorkflowStarter,
        inbound: InboundHandler,
        answers: ApprovalAnswerHandler,
        config: Callable[[], MailConfig],
    ) -> None:
        self._parser = parser
        self._senders = senders
        self._router = router
        self._threading = threading
        self._composer = composer
        self._approvals = approvals
        self._hold = hold
        self._outbox = outbox
        self._workflows = workflows
        self._inbound = inbound
        self._answers = answers
        self._config = config

    async def receive(self, mail: ReceivedMail, release_of: str | None = None) -> None:
        try:
            parsed = self._parser.parse(mail)
        except Exception as exc:
            log.warning("mail %s could not be read: %s", mail.transport_id, exc)
            await self._set_aside(mail, None, HoldReason.MALFORMED, str(exc)[:200], release_of)
            return
        settings = self._outbox.settings()
        domain = settings.inbound_domain
        guard = MailLoopGuard([settings.mail_from or ""], domain)
        if guard.ignores(parsed):
            log.info("mail from %s not answered: automatic or ai-os's own", parsed.senders)
            return
        if MailApprovalReplies.is_approval_address(parsed.recipients, domain):
            await self._approval_reply(mail, parsed, domain)
            return
        if not parsed.message_id:
            parsed = parsed.model_copy(
                update={"message_id": f"<{mail.transport_id or 'mail'}@aios.invalid>"}
            )
        if self._threading.seen(parsed.message_id) and release_of is None:
            log.info("mail %s seen before; dropped", parsed.message_id)
            return
        verdict = self._senders.check(mail, parsed)
        user = verdict.user
        if (
            release_of is not None
            and verdict.reason is HoldReason.NOT_AUTHENTICATED
            and len(parsed.senders) == 1
        ):
            user = self._senders.user_of(parsed.sender)  # an administrator vouched for it
        stranger_ok = verdict.reason is HoldReason.UNKNOWN_SENDER
        route = self._router.route(parsed, domain, user) if user or stranger_ok else None
        if user is None and route is None:
            await self._set_aside(
                mail,
                parsed,
                verdict.reason or HoldReason.UNKNOWN_SENDER,
                verdict.detail,
                release_of,
            )
            return
        if route is None and not self._config().default_agent:
            await self._set_aside(mail, parsed, HoldReason.NO_ROUTE, "no route", release_of)
            return
        await self._deliver(mail, parsed, user, route)
        if release_of is not None:
            await self._hold.delete(release_of)

    async def _deliver(
        self, mail: ReceivedMail, parsed: ParsedMail, user: User | None, route: MailRoute | None
    ) -> None:
        sorted_ = MailAttachmentSorter.sort(parsed.attachments, self._config().max_attachments)
        authentication = mail.authentication.summary()
        alias = next(
            (
                r
                for r in parsed.recipients
                if r.endswith("@" + (self._outbox.settings().inbound_domain or "-"))
            ),
            None,
        )
        account = self._account(user, parsed.sender) if user else None
        if route is not None and route.workflow is not None:
            run_user = self._router.run_user(route, user)
            assert run_user is not None
            known = account is not None
            binding = (
                self._threading.binding_for(account.address, parsed.message_id, parsed.refers_to())
                if account is not None
                else self._console_binding(run_user, parsed.message_id)
            )
            if account is not None:
                await self._threading.remember(
                    binding, parsed.message_id, MailDirection.INBOUND, parsed.subject, alias
                )
            shown = self._composer.compose(
                parsed, authentication, trust_own_text=known, unopened=sorted_.unopened
            )
            await self._workflows.start(
                route, parsed, run_user, binding, shown, sorted_.files, answer=known
            )
            return
        assert account is not None
        binding = self._threading.binding_for(
            account.address, parsed.message_id, parsed.refers_to()
        )
        await self._threading.remember(
            binding, parsed.message_id, MailDirection.INBOUND, parsed.subject, alias
        )
        text = self._composer.compose(
            parsed, authentication, route=route, unopened=sorted_.unopened
        )
        await self._inbound.handle(
            InboundMessage(
                binding=binding,
                sender=account,
                text=text,
                images=sorted_.images,
                files=sorted_.files,
                agent=route.agent if route is not None else None,
                answers_approvals=False,
                steers=False,
            )
        )

    async def _approval_reply(
        self, mail: ReceivedMail, parsed: ParsedMail, domain: str | None
    ) -> None:
        outcome = await self._approvals.answer(mail, parsed, domain, self._answers)
        if outcome is not ApprovalReplyOutcome.NOT_UNDERSTOOD:
            return
        binding = ChannelBinding(channel="mail", address=parsed.sender, thread=parsed.message_id)
        await self._threading.remember(
            binding, parsed.message_id, MailDirection.INBOUND, parsed.subject
        )
        await self._outbox.reply(binding, NOT_UNDERSTOOD)

    async def _set_aside(
        self,
        mail: ReceivedMail,
        parsed: ParsedMail | None,
        reason: HoldReason,
        detail: str,
        release_of: str | None,
    ) -> None:
        if release_of is not None:
            log.warning("released mail %s still not taken: %s (%s)", release_of, reason, detail)
            return
        if self._config().unknown_senders is UnknownSenders.REFUSE:
            log.info(
                "mail from %s refused: %s (%s)", parsed.senders if parsed else "?", reason, detail
            )
            return
        await self._hold.hold(mail, parsed, reason, detail)

    @staticmethod
    def _account(user: User, address: str) -> ChannelAccount:
        """The user's mail account as written on the user (the console's spelling)."""
        return next(
            (a for a in user.accounts if a.channel == "mail" and a.address.lower() == address),
            ChannelAccount(channel="mail", address=address),
        )

    @staticmethod
    def _console_binding(user: User, message_id: str) -> ChannelBinding:
        """A stranger's mail is shown in the console only, to the user its run acts
        as: a mail binding would send that conversation's answers to the stranger."""
        web = user.account_for("web")
        return ChannelBinding(
            channel="web",
            address=web.address if web else user.id,
            thread=f"mail-{MailThreading.key(message_id)}",
        )

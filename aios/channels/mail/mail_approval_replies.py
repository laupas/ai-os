import hashlib
import logging
import re
import secrets

from aios.approvals.approval_answer_handler import ApprovalAnswerHandler
from aios.channels.mail.approval_reply_outcome import ApprovalReplyOutcome
from aios.channels.mail.mail_sender_check import MailSenderCheck
from aios.channels.mail.parsed_mail import ParsedMail
from aios.channels.mail.quote_splitter import QuoteSplitter
from aios.channels.mail.received_mail import ReceivedMail
from aios.common.clock import Clock
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_status import ApprovalStatus
from aios.entities.mail.mail_approval_token import MailApprovalToken
from aios.entities.users.channel_account import ChannelAccount
from aios.storage.collection import Collection

log = logging.getLogger(__name__)

PREFIX = "approve-"
TOKEN = re.compile(r"^approve-([0-9a-f]{32})$")


class MailApprovalReplies:
    """Answering an approval by mail, which only a reply to that very approval mail
    can do. The mail is sent with `Reply-To: approve-<token>@<inbound domain>`,
    a 128-bit secret made for that approval and that recipient and kept only as a
    hash. A reply answers only if every check holds:

    1. it was delivered to a token address whose hash is a live token;
    2. its In-Reply-To or References names the approval mail's Message-ID;
    3. the receiving server found DKIM *and* DMARC passed, whatever `mail.require`
       asks of other mail;
    4. it is from the address the approval was sent to, and that user may answer
       it (`ApprovalAnswerHandler`, as for a button);
    5. what the sender wrote (the quote and signature cut off) is exactly one of
       the options and nothing else, and nothing is attached;
    6. the token was not used before.

    Anything else answers nothing. A reply that passes 1 to 4 and fails 5 is
    `NOT_UNDERSTOOD`, so its sender can be told; every other failure is refused
    silently. The token is spent by any reply that passes 1 to 4."""

    def __init__(
        self,
        tokens: Collection[MailApprovalToken],
        approvals: Collection[Approval],
        senders: MailSenderCheck,
        clock: Clock,
    ) -> None:
        self._tokens = tokens
        self._approvals = approvals
        self._senders = senders
        self._clock = clock

    @staticmethod
    def token_in(recipients: list[str], domain: str | None) -> str | None:
        for address in recipients:
            local, _, at = address.lower().partition("@")
            if domain and at != domain.lower():
                continue
            found = TOKEN.match(local)
            if found:
                return found.group(1)
        return None

    @staticmethod
    def is_approval_address(recipients: list[str], domain: str | None) -> bool:
        """Mail to an `approve-…` address is for this class only, never a chat."""
        return any(
            a.lower().partition("@")[0].startswith(PREFIX)
            and (not domain or a.lower().partition("@")[2] == domain.lower())
            for a in recipients
        )

    @staticmethod
    def new_token() -> str:
        return secrets.token_hex(16)

    async def issue(self, token: str, approval_id: str, address: str, message_id: str) -> None:
        await self._tokens.put(
            MailApprovalToken(
                id=self._hash(token),
                approval_id=approval_id,
                address=address.lower(),
                message_id=message_id,
                created_at=self._clock.now(),
            )
        )

    async def answer(
        self,
        received: ReceivedMail,
        mail: ParsedMail,
        domain: str | None,
        answers: ApprovalAnswerHandler,
    ) -> ApprovalReplyOutcome:
        token = self.token_in(mail.recipients, domain)
        record = self._tokens.get(self._hash(token)) if token else None
        approval = self._approvals.get(record.approval_id) if record else None
        if record is None or approval is None or approval.status is not ApprovalStatus.PENDING:
            return self._refuse(mail, "no live token")  # 1
        if record.message_id not in mail.refers_to():
            return self._refuse(mail, "does not reply to the approval mail")  # 2
        if not received.authentication.strong:
            return self._refuse(mail, received.authentication.summary())  # 3
        user = self._senders.user_of(mail.sender) if len(mail.senders) == 1 else None
        if user is None or mail.sender != record.address:
            return self._refuse(mail, "not the approval's recipient")  # 4
        if record.used:
            return self._refuse(mail, "token already used")  # 6
        await self._tokens.put(record.model_copy(update={"used": True}))
        own = QuoteSplitter.split(mail.text).own
        option = approval.option_matching(own) if own and "\n" not in own.strip() else None
        if option is None or mail.attachments:
            log.info("approval %s: mail reply not understood", approval.id)
            return ApprovalReplyOutcome.NOT_UNDERSTOOD  # 5
        account = next(
            a for a in user.accounts if a.channel == "mail" and a.address.lower() == mail.sender
        )
        if not await answers.answer(
            approval.id, option, ChannelAccount(channel="mail", address=account.address)
        ):
            return self._refuse(mail, "the approval service refused the answer")  # 4
        log.info("approval %s answered %r by mail from %s", approval.id, option, mail.sender)
        return ApprovalReplyOutcome.ANSWERED

    @staticmethod
    def _refuse(mail: ParsedMail, why: str) -> ApprovalReplyOutcome:
        log.warning("mail reply to an approval address from %s refused: %s", mail.sender, why)
        return ApprovalReplyOutcome.REFUSED

    @staticmethod
    def _hash(token: str | None) -> str:
        return hashlib.sha256((token or "").encode()).hexdigest()

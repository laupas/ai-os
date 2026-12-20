import asyncio
import logging
from collections.abc import Callable

from aios.approvals.allow_offer import AllowOffer
from aios.approvals.allow_refused_error import AllowRefusedError
from aios.approvals.allow_request import AllowRequest
from aios.approvals.allow_rule_writer import AllowRuleWriter
from aios.approvals.approval_answer_handler import ApprovalAnswerHandler
from aios.approvals.approval_audit import ApprovalAudit
from aios.approvals.approval_batcher import ApprovalBatcher
from aios.approvals.approval_listener import ApprovalListener
from aios.approvals.approval_presenter_resolver import ApprovalPresenterResolver
from aios.approvals.approver_check import ApproverCheck
from aios.approvals.approver_judge import ApproverJudge
from aios.approvals.batch_outcome import BatchOutcome
from aios.approvals.batchable import Batchable
from aios.approvals.tool_input_preview import ToolInputPreview
from aios.common.clock import Clock
from aios.common.id_generator import IdGenerator
from aios.config_repo.as_author import AsAuthor
from aios.config_repo.change_author import ChangeAuthor
from aios.config_repo.current_author import AIOS, CurrentAuthor
from aios.conversations.conversation_event import ConversationEvent
from aios.conversations.conversation_observer import ConversationObserver
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_batch import ApprovalBatch
from aios.entities.approvals.approval_call import ApprovalCall
from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.approvals.approval_preview import ApprovalPreview
from aios.entities.approvals.approval_status import ApprovalStatus
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.users.account_index import AccountIndex
from aios.users.authorizer import Authorizer

log = logging.getLogger(__name__)

GUEST_CHANNEL = "embed"
"""The visitors' shared user's channel (`consolidation_job.GUEST_CHANNEL`)."""


class ApprovalService(ApprovalAnswerHandler):
    """Puts a question to a human and waits for the answer.

    The question is shown wherever its conversation is: on every channel it is
    bound to, and to the observers (the web console). The first valid answer wins.
    Approvals are stored, but the waiting turn lives only in memory: after a
    restart, pending approvals are marked expired rather than resumed.

    A detached approval (`submit`) has no turn waiting: it is shown in the console to
    whoever may answer it, its listeners act on the answer, and it stays pending
    across a restart.

    Who may answer is `ApproverJudge`'s alone. Each answer is audited
    (`ApprovalAudit`) as its answerer, wherever they answered. A Yes may also allow
    calls like it from now on (`AllowRuleWriter`); several approvals waiting at one
    place are offered together (`ApprovalBatcher`), each still answered on its own.
    """

    def __init__(
        self,
        approvals: Collection[Approval],
        users: Collection[User],
        authorizer: Authorizer,
        presenters: ApprovalPresenterResolver,
        clock: Clock,
        ids: IdGenerator,
        timeout_seconds: Callable[[], float],
        conversations: Collection[Conversation] | None = None,
        observers: list[ConversationObserver] | None = None,
        listeners: list[ApprovalListener] | None = None,
        checks: Callable[[], list[ApproverCheck]] = list,
        judge: ApproverJudge | None = None,
        audit: ApprovalAudit | None = None,
        rules: AllowRuleWriter | None = None,
        batcher: ApprovalBatcher | None = None,
        batches: Collection[ApprovalBatch] | None = None,
    ) -> None:
        self._approvals = approvals
        self._users = users
        self._authorizer = authorizer
        self._presenters = presenters
        self._clock = clock
        self._ids = ids
        self._timeout = timeout_seconds
        self._conversations = conversations
        self._observers = list(observers or [])
        self._listeners = list(listeners or [])
        # The checks are a getter: they are built after this service, by what needs it.
        self._judge = judge or ApproverJudge(authorizer, checks, users)
        self._audit = audit
        self._rules = rules
        self._batcher = batcher
        self._batches = batches
        self._waiting: dict[str, asyncio.Future[str]] = {}

    async def request(
        self,
        conversation_id: str,
        binding: ChannelBinding,
        question: str,
        options: list[str],
        approver_permission: Permission = Permission.APPROVE,
        voice_answerable: bool = False,
        preview: ApprovalPreview | None = None,
        change: ApprovalChange | None = None,
        call: ApprovalCall | None = None,
        requester_id: str | None = None,
    ) -> str | None:
        """Returns the chosen option, or None if nobody answered in time. `call`: the
        tool call, for a question its approver may allow from now on. `requester_id`:
        the person it is asked for (`Approval.requester_id`)."""
        approval = await self._approvals.put(
            Approval(
                id=self._ids.new_id(),
                conversation_id=conversation_id,
                binding=binding,
                question=question,
                options=options,
                preview=preview,
                approver_permission=approver_permission,
                change=change,
                call=call,
                requester_id=self._requester(requester_id),
                voice_answerable=voice_answerable,
                created_at=self._clock.now(),
            )
        )
        future: asyncio.Future[str] = asyncio.get_running_loop().create_future()
        self._waiting[approval.id] = future
        try:
            await self._present(approval)
            return await asyncio.wait_for(future, self._timeout())
        except TimeoutError:
            await self._expire(approval.id)
            return None
        except asyncio.CancelledError:
            await self._expire(approval.id)
            raise
        finally:
            self._waiting.pop(approval.id, None)

    async def submit(
        self,
        conversation_id: str,
        binding: ChannelBinding,
        question: str,
        subject: str,
        approver_permission: Permission,
        preview: ApprovalPreview | None = None,
        requester_id: str | None = None,
    ) -> Approval:
        """Asks without waiting. The approval is only stored: the console's Approvals
        page lists it to whoever may answer it. It is not shown in its conversation,
        on a channel or to the tabs watching it, whose people need not be the ones
        to answer. The listeners get the answer."""
        return await self._approvals.put(
            Approval(
                id=self._ids.new_id(),
                conversation_id=conversation_id,
                binding=binding,
                question=question,
                options=["Yes", "No"],
                preview=preview,
                approver_permission=approver_permission,
                requester_id=self._requester(requester_id),
                subject=subject,
                created_at=self._clock.now(),
            )
        )

    def _requester(self, user_id: str | None) -> str | None:
        """The person a question is for; never a visitor, who answers nothing."""
        user = self._users.get(user_id) if user_id else None
        if user is None or user.account_for(GUEST_CHANNEL) is not None:
            return None
        return user.id

    async def withdraw(self, approval_id: str) -> None:
        """Ends a detached approval nobody answered (it expired)."""
        await self._expire(approval_id)

    @property
    def judge(self) -> ApproverJudge:
        return self._judge

    def may_answer(self, user: User | None, approval: Approval) -> bool:
        """Whether `user` holds the right this approval asks for, or a check lets them
        answer it all the same."""
        return self._judge.may_answer(user, approval)

    def allow_refusal(
        self, approval: Approval, user: User | None, allow: AllowRequest
    ) -> str | None:
        """Why a Yes with `allow` would not make a rule; None when it would."""
        if self._rules is None or user is None:
            return "Allowing from now on is not available here."
        return self._rules.refusal(approval.model_copy(update={"answer": "Yes"}), user, allow)

    async def answer(
        self,
        approval_id: str,
        answer: str,
        sender: ChannelAccount,
        allow: AllowRequest | None = None,
        batch_id: str | None = None,
    ) -> bool:
        approval = self._approvals.get(approval_id)
        if approval is None or approval.status is not ApprovalStatus.PENDING:
            return False
        option = approval.option_matching(answer)
        if option is None:
            return False
        user = AccountIndex.user_of(self._users, sender.channel, sender.address)
        if not self.may_answer(user, approval):
            log.warning("approval %s: %s may not answer", approval_id, sender.address)
            return False
        assert user is not None
        answered = await self._approvals.put(
            approval.model_copy(
                update={
                    "status": ApprovalStatus.ANSWERED,
                    "answer": option,
                    "answered_by": user.id,
                    "answered_at": self._clock.now(),
                    "batch_id": batch_id,
                }
            )
        )
        future = self._waiting.get(approval_id)
        if future is not None and not future.done():
            future.set_result(option)
        if answered.subject is not None:
            for listener in self._listeners:
                try:
                    await listener.answered(answered)
                except Exception:
                    log.exception("approval %s: a listener failed", approval_id)
        await AsAuthor.run(self._author(user, sender), lambda: self._after(answered, user, allow))
        return True

    def waiting_in(self, conversation_id: str) -> bool:
        """Whether a turn of the conversation waits for an answer (an approval or
        `ask_human`), not counting detached approvals."""
        return bool(
            self._approvals.filter(
                lambda a: (
                    a.status is ApprovalStatus.PENDING
                    and a.subject is None
                    and a.conversation_id == conversation_id
                )
            )
        )

    async def approve_all(self, batch_id: str, sender: ChannelAccount) -> BatchOutcome | None:
        """Yes to each approval of the batch that is still pending and the sender may
        answer, each answered, checked and audited on its own. A configuration
        change is left to be reviewed by itself."""
        if self._batches is None:
            return None
        batch = self._batches.get(batch_id)
        if batch is None:
            return None
        return await self._approve_each(batch, sender)

    async def approve_listed(self, ids: list[str], sender: ChannelAccount) -> BatchOutcome:
        """The console's "approve all": the approvals the caller saw, as a new batch."""
        batch = ApprovalBatch(id=self._ids.new_id(), approval_ids=ids, created_at=self._clock.now())
        if self._batches is not None:
            batch = await self._batches.put(batch)
        return await self._approve_each(batch, sender)

    async def _approve_each(self, batch: ApprovalBatch, sender: ChannelAccount) -> BatchOutcome:
        user = AccountIndex.user_of(self._users, sender.channel, sender.address)
        outcome = BatchOutcome()
        for approval_id in batch.approval_ids:
            approval = self._approvals.get(approval_id)
            if approval is not None and not Batchable.of(approval):
                if approval.status is ApprovalStatus.PENDING:
                    outcome.left_for_review += 1
                continue
            if await self.answer(approval_id, "Yes", sender, batch_id=batch.id):
                outcome.approved += 1
                outcome.approved_ids.append(approval_id)
            else:
                outcome.skipped += 1
        if user is not None:
            if self._batches is not None:
                await self._batches.put(
                    batch.model_copy(
                        update={"decided_by": user.id, "decided_at": self._clock.now()}
                    )
                )
            if self._audit is not None:
                audit = self._audit
                await AsAuthor.run(
                    self._author(user, sender), lambda: audit.batch(batch.id, outcome.text())
                )
        return outcome

    async def _after(self, approval: Approval, user: User, allow: AllowRequest | None) -> None:
        """What follows an answer, as its answerer: the rule it asked for, then the record."""
        if allow is not None and self._rules is not None and approval.answer == "Yes":
            try:
                rule = await self._rules.make(approval, user, allow)
                approval = await self._approvals.put(
                    approval.model_copy(update={"rule_id": rule.id})
                )
            except AllowRefusedError as exc:
                log.warning("approval %s: no rule made: %s", approval.id, exc)
            except Exception:
                log.exception("approval %s: could not make its rule", approval.id)
        if self._audit is not None:
            try:
                await self._audit.answered(approval)
            except Exception:
                log.exception("approval %s: could not record the answer", approval.id)

    @staticmethod
    def _author(user: User, sender: ChannelAccount) -> ChangeAuthor:
        """The console's request already names its caller (and token); an answer from a
        channel is its user's, with the address it came from."""
        current = CurrentAuthor.get()
        if current != AIOS:
            return current
        web = user.account_for("web")
        email = web.address if web is not None else f"{sender.channel}:{sender.address}"
        return ChangeAuthor(name=user.name, email=email)

    async def answer_from_text(
        self, conversation_id: str, sender: ChannelAccount, text: str
    ) -> bool:
        """Treats a chat message as an answer when it matches a pending approval of
        its conversation, whichever channel the question was shown on."""
        candidates = self._approvals.filter(
            lambda a: (
                a.status is ApprovalStatus.PENDING
                and a.subject is None
                and a.conversation_id == conversation_id
                and a.option_matching(text) is not None
            )
        )
        if not candidates:
            return False
        latest = max(candidates, key=lambda a: a.created_at)
        return await self.answer(latest.id, text, sender)

    async def _present(self, approval: Approval) -> None:
        conversation = (
            self._conversations.get(approval.conversation_id) if self._conversations else None
        )
        bindings = list(conversation.bindings) if conversation else []
        if not any(b.same_place(approval.binding) for b in bindings):
            bindings = [approval.binding, *bindings]
        for binding in bindings:
            try:
                presenter = self._presenters.presenter_for(binding.channel)
                await presenter.present(approval.model_copy(update={"binding": binding}))
            except KeyError:
                continue  # a channel no longer enabled
            except Exception:
                log.exception("could not show approval %s on %s", approval.id, binding.channel)
        event = ConversationEvent(
            conversation_id=approval.conversation_id,
            kind="approval",
            text=approval.question,
            approval_id=approval.id,
            options=approval.options,
            preview=approval.preview,
            voice_answerable=approval.voice_answerable,
            configuration=not Batchable.of(approval),
            allow=[
                {"scope": scope.value, "label": AllowOffer.label(approval, scope)}
                for scope in AllowOffer.scopes(approval)
            ],
            arguments=sorted(approval.call.tool_input) if approval.call else [],
            tool=ToolInputPreview.tool_title(approval.call.tool_name) if approval.call else None,
            agent=approval.call.agent if approval.call else None,
        )
        for observer in self._observers:
            observer.notify(event)
        if self._batcher is not None:
            try:
                await self._batcher.shown(approval, bindings)
            except Exception:
                log.exception("could not batch approval %s", approval.id)

    async def expire_pending(self) -> None:
        """After a restart: the turns that waited are gone. Detached approvals keep."""
        for approval in self._approvals.filter(
            lambda a: a.status is ApprovalStatus.PENDING and a.subject is None
        ):
            await self._expire(approval.id)

    async def _expire(self, approval_id: str) -> None:
        approval = self._approvals.get(approval_id)
        if approval is not None and approval.status is ApprovalStatus.PENDING:
            await self._approvals.put(
                approval.model_copy(update={"status": ApprovalStatus.EXPIRED})
            )

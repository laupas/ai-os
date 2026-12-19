import asyncio
import logging
from collections.abc import Callable

from aios.approvals.approval_answer_handler import ApprovalAnswerHandler
from aios.approvals.approval_listener import ApprovalListener
from aios.approvals.approval_presenter_resolver import ApprovalPresenterResolver
from aios.approvals.approver_check import ApproverCheck
from aios.common.clock import Clock
from aios.common.id_generator import IdGenerator
from aios.conversations.conversation_event import ConversationEvent
from aios.conversations.conversation_observer import ConversationObserver
from aios.entities.approvals.approval import Approval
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


class ApprovalService(ApprovalAnswerHandler):
    """Puts a question to a human and waits for the answer.

    The question is shown wherever its conversation is: on every channel it is
    bound to, and to the observers (the web console). The first valid answer wins.
    Approvals are stored, but the waiting turn lives only in memory: after a
    restart, pending approvals are marked expired rather than resumed.

    A detached approval (`submit`) has no turn waiting: it is shown in the console to
    whoever may answer it, its listeners act on the answer, and it stays pending
    across a restart.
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
        # A getter: the checks are built after this service, by what needs it.
        self._checks = checks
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
    ) -> str | None:
        """Returns the chosen option, or None if nobody answered in time."""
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
                subject=subject,
                created_at=self._clock.now(),
            )
        )

    async def withdraw(self, approval_id: str) -> None:
        """Ends a detached approval nobody answered (it expired)."""
        await self._expire(approval_id)

    def may_answer(self, user: User | None, approval: Approval) -> bool:
        """Whether `user` holds the right this approval asks for, or a check lets them
        answer it all the same."""
        if user is None:
            return False
        if self._authorizer.has(user, approval.approver_permission):
            return True
        return any(check.allows(user, approval) for check in self._checks())

    async def answer(self, approval_id: str, answer: str, sender: ChannelAccount) -> bool:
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
        )
        for observer in self._observers:
            observer.notify(event)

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

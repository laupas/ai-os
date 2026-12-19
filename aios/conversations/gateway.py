import asyncio
import logging
import uuid

from aios.approvals.approval_service import ApprovalService
from aios.channels.channel_directory import ChannelDirectory
from aios.channels.phrase import Phrase
from aios.channels.phrases import Phrases
from aios.conversations.conversation_continuer import ConversationContinuer
from aios.conversations.conversation_delivery import ConversationDelivery
from aios.conversations.conversation_event import ConversationEvent
from aios.conversations.conversation_lock_manager import ConversationLockManager
from aios.conversations.conversation_observer import ConversationObserver
from aios.conversations.conversation_resolver import ConversationResolver
from aios.conversations.document_keeper import DocumentKeeper
from aios.conversations.image_store import ImageStore
from aios.conversations.inbound_file import InboundFile
from aios.conversations.inbound_handler import InboundHandler
from aios.conversations.inbound_image import InboundImage
from aios.conversations.inbound_message import InboundMessage
from aios.conversations.invalid_image_error import InvalidImageError
from aios.conversations.message_recorder import MessageRecorder
from aios.conversations.started_turn import StartedTurn
from aios.conversations.turn_answer import TurnAnswer
from aios.conversations.turn_asker import TurnAsker
from aios.conversations.turn_canceller import TurnCanceller
from aios.conversations.turn_end import TurnEnd
from aios.conversations.turn_starter import TurnStarter
from aios.engine.agent_engine import AgentEngine
from aios.engine.text_delta import TextDelta
from aios.engine.turn_failed_error import TurnFailedError
from aios.engine.turn_refused_error import TurnRefusedError
from aios.engine.turn_request import TurnRequest
from aios.entities.artifacts.artifact import Artifact
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.conversations.message_role import MessageRole
from aios.entities.conversations.stored_image import StoredImage
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.language import Language
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.progress.progress_event import ProgressEvent
from aios.steering.steer import Steer
from aios.steering.steering_inbox import SteeringInbox
from aios.storage.collection import Collection
from aios.users.account_index import AccountIndex
from aios.users.authorizer import Authorizer
from aios.users.user_language import UserLanguage

log = logging.getLogger(__name__)

MAX_IMAGES = 10
NOTICE_CHARS = 60


class Gateway(InboundHandler, TurnStarter, TurnAsker, ConversationContinuer):
    """Inbound message -> who is it -> which conversation -> agent turn -> reply.

    A conversation may live in several places (a Slack thread and the web console):
    the reply, progress and the user's own message go to all of them through
    `ConversationDelivery`. `observers` see each turn's progress, its streamed text
    and its end; the messages themselves reach them from the `MessageRecorder`.

    Images sent with a message are kept in `images` (checked and scaled down
    there), shown with the message and handed to the agent with its text; at most
    `MAX_IMAGES` of them, and a message with images never answers an approval.
    Documents sent with a message (PDFs, Excel, Word, PowerPoint, CSV and text
    files) are kept as artifacts of the conversation (`documents`) and read by the
    agent with its text.

    A message its user sends while a turn of theirs runs is offered to that turn
    (`steering`) and waits for the conversation as any other: if the turn took it
    by then, it was answered there and starts nothing; otherwise it is a turn of its
    own. Only a turn that answers a person's message takes messages: not a trigger's,
    a workflow step's or one started by MCP.
    """

    def __init__(
        self,
        users: Collection[User],
        authorizer: Authorizer,
        resolver: ConversationResolver,
        recorder: MessageRecorder,
        locks: ConversationLockManager,
        canceller: TurnCanceller,
        engine: AgentEngine,
        channels: ChannelDirectory,
        approvals: ApprovalService,
        observers: list[ConversationObserver] | None = None,
        delivery: ConversationDelivery | None = None,
        images: ImageStore | None = None,
        languages: UserLanguage | None = None,
        documents: DocumentKeeper | None = None,
        steering: SteeringInbox | None = None,
    ) -> None:
        self._languages = languages or UserLanguage(lambda: Language.EN)
        self._users = users
        self._authorizer = authorizer
        self._resolver = resolver
        self._recorder = recorder
        self._locks = locks
        self._canceller = canceller
        self._engine = engine
        self._channels = channels
        self._approvals = approvals
        self._observers = list(observers or [])
        self._delivery = delivery or ConversationDelivery(channels)
        self._images = images
        self._documents = documents
        self._steering = steering

    async def handle(self, message: InboundMessage) -> None:
        user = self._chat_user(message.sender)
        if user is None:
            log.warning(
                "refused message from %s:%s", message.sender.channel, message.sender.address
            )
            await self._channels.get(message.binding.channel).send(
                message.binding, Phrases.text(Phrase.NOT_ALLOWED, self._languages.of(None))
            )
            return
        known = self._resolver.find(message.binding)
        if (
            known is not None
            and message.answers_approvals
            and not message.voice
            and not message.images
            and not message.files
            and await self._approvals.answer_from_text(known.id, message.sender, message.text)
        ):
            return
        await self._converse(
            user,
            message.binding,
            message.text,
            voice=message.voice,
            images=message.images,
            files=message.files,
            agent=message.agent,
            steer=message.steers,
        )

    async def start_turn(
        self,
        user: User,
        bindings: list[ChannelBinding],
        text: str,
        agent: str | None = None,
        trigger_id: str | None = None,
        team_ids: list[str] | None = None,
        started_from: str | None = None,
    ) -> StartedTurn | None:
        if not self._authorizer.has(user, Permission.CHAT):
            log.warning("not starting a turn for %s: no chat permission", user.id)
            return None
        conversation = await self._resolver.resolve(bindings[0], user, agent)
        for binding in bindings[1:]:
            conversation = await self._resolver.attach(conversation, binding)
        marks: dict[str, object] = {"team_ids": team_ids} if team_ids else {}
        if started_from:
            marks["started_from"] = started_from
        if trigger_id:
            marks["trigger_id"] = trigger_id
        if marks:
            await self._resolver.update(conversation.id, **marks)
        end = await self._converse(user, bindings[0], text, mirror=False, trigger_id=trigger_id)
        return StartedTurn(conversation_id=conversation.id, result=end.result, error=end.error)

    async def ask(
        self,
        user: User,
        binding: ChannelBinding,
        text: str,
        agent: str | None = None,
        workflow: str | None = None,
        title: str | None = None,
        documents: list[Artifact] | None = None,
        trigger_id: str | None = None,
    ) -> TurnAnswer:
        if not self._authorizer.has(user, Permission.CHAT):
            raise TurnFailedError(f"{user.name} may not chat with ai-os")
        conversation = await self._resolver.resolve(binding, user, agent)
        if title and conversation.title is None:
            await self._resolver.update(conversation.id, title=title)
        end = await self._converse(
            user,
            binding,
            text,
            mirror=False,
            workflow=workflow,
            documents=documents,
            trigger_id=trigger_id,
        )
        result = end.result
        if result is None:
            why = f": {end.error}" if end.error else ""
            raise TurnFailedError(
                f"the agent's turn failed or was stopped{why}; its conversation says why"
            )
        cost = result.metrics.total_usd if result.metrics else 0.0
        return TurnAnswer(
            conversation_id=conversation.id, text=result.text, cost_usd=cost, metrics=result.metrics
        )

    async def continue_conversation(self, conversation_id: str, user_id: str, text: str) -> bool:
        user = self._users.get(user_id)
        conversation = self._resolver.get(conversation_id)
        if (
            user is None
            or not self._authorizer.has(user, Permission.CHAT)
            or conversation is None
            or not conversation.bindings
            or not conversation.readable_by(user)
        ):
            log.warning("not continuing conversation %s for %s", conversation_id, user_id)
            return False
        await self._converse(user, conversation.bindings[0], text, mirror=False)
        return True

    async def cancel(self, binding: ChannelBinding, sender: ChannelAccount) -> bool:
        if self._chat_user(sender) is None:
            return False
        conversation = self._resolver.find(binding)
        return conversation is not None and self._canceller.cancel(conversation.id)

    def is_known(self, binding: ChannelBinding) -> bool:
        return self._resolver.find(binding) is not None

    async def _converse(
        self,
        user: User,
        binding: ChannelBinding,
        text: str,
        mirror: bool = True,
        voice: bool = False,
        trigger_id: str | None = None,
        images: list[InboundImage] | None = None,
        workflow: str | None = None,
        files: list[InboundFile] | None = None,
        agent: str | None = None,
        documents: list[Artifact] | None = None,
        steer: bool = False,
    ) -> TurnEnd:
        """How the turn ended: its result, or none when it failed or was stopped
        (and said so), or went into the turn that was running (`steer`).
        `files` are documents sent with the message, kept here; `documents` ones
        already kept (a workflow step's)."""
        conversation = await self._resolver.resolve(binding, user, agent)
        kept, unreadable = await self._keep_images(conversation.id, images or [])
        if unreadable and not kept and not text.strip():
            await self._reply(conversation.id, self._phrase(Phrase.NO_IMAGE, user), binding.channel)
            return TurnEnd(error="no image in the message could be opened")
        await self._recorder.record(
            conversation.id,
            MessageRole.USER,
            text,
            binding.channel,
            user.id,
            images=[i.ref() for i in kept],
        )
        if mirror:
            await self._delivery.mirror(conversation, binding, user, self._mirrored(text, kept))
        offered = (
            await self._offer(conversation, user, text)
            if steer and not images and not files
            else None
        )
        if unreadable:
            text = f"{text}\n\n({unreadable} attached file(s) could not be opened as an image.)"
        papers = list(documents or [])
        if files:
            if self._documents is None:
                refused = [f.name for f in files]
            else:
                new, refused = await self._documents.keep(
                    conversation.id, user.id, binding.channel, files
                )
                papers += new
            if refused:
                names = ", ".join(refused)
                text = (
                    f"{text}\n\n(Not opened, no PDF, Office file (.xlsx, .docx, .pptx) "
                    f"or text file up to 32 MB: {names}.)"
                )
        async with self._locks.hold(conversation.id):
            if offered is not None and self._steering is not None:
                if not self._steering.withdraw(offered):
                    return TurnEnd()  # the turn before took it and answered it
            task = asyncio.create_task(
                self._run_turn(
                    conversation.id,
                    user,
                    binding,
                    text,
                    voice,
                    trigger_id,
                    kept,
                    workflow,
                    papers,
                    steerable=steer,
                )
            )
            self._canceller.track(conversation.id, task)
            try:
                return await task
            except asyncio.CancelledError:
                current = asyncio.current_task()
                if current is not None and current.cancelling():
                    raise  # we are shutting down, not a Stop from the user
                await self._reply(
                    conversation.id, self._phrase(Phrase.STOPPED, user), binding.channel
                )
                return TurnEnd(error="stopped")
            finally:
                self._canceller.forget(conversation.id)

    async def _offer(self, conversation: Conversation, user: User, text: str) -> Steer | None:
        """Offers the message to the turn running in the conversation, if that is a
        turn of its sender's; the message then waits there to be taken."""
        if self._steering is None or not text.strip():
            return None
        excerpt = " ".join(text.split())
        if len(excerpt) > NOTICE_CHARS:
            excerpt = excerpt[: NOTICE_CHARS - 1].rstrip() + "…"
        steer = Steer(
            id=uuid.uuid4().hex,
            conversation_id=conversation.id,
            user_id=user.id,
            sender_name=user.name,
            text=text,
            notice=self._phrase(Phrase.STEER_TAKEN, user).format(text=excerpt),
        )
        if not self._steering.offer(steer):
            return None
        if self._approvals.waiting_in(conversation.id):
            # The message is no answer: say so, or the user waits for nothing.
            label = self._phrase(Phrase.STEER_AFTER_QUESTION, user)
            await self._delivery.report(conversation, ProgressEvent.steered(label))
            self._notify(conversation.id, "progress", text=label)
        return steer

    async def _keep_images(
        self, conversation_id: str, images: list[InboundImage]
    ) -> tuple[list[StoredImage], int]:
        """The images kept for the agent, and how many could not be opened."""
        if self._images is None:
            return [], len(images)
        kept: list[StoredImage] = []
        unreadable = 0
        for image in images[:MAX_IMAGES]:
            try:
                kept.append(await self._images.add(conversation_id, image.data))
            except InvalidImageError as exc:
                log.warning("image %s not kept: %s", image.name, exc)
                unreadable += 1
        return kept, unreadable

    @staticmethod
    def _mirrored(text: str, images: list[StoredImage]) -> str:
        """The message as other places of the conversation show it."""
        if not images:
            return text
        note = "🖼️ 1 image" if len(images) == 1 else f"🖼️ {len(images)} images"
        return f"{text}\n{note}".strip()

    def _phrase(self, phrase: Phrase, user: User) -> str:
        return Phrases.text(phrase, self._languages.of(user))

    def _chat_user(self, sender: ChannelAccount) -> User | None:
        user = AccountIndex.user_of(self._users, sender.channel, sender.address)
        return user if self._authorizer.has(user, Permission.CHAT) else None

    async def _run_turn(
        self,
        conversation_id: str,
        user: User,
        binding: ChannelBinding,
        text: str,
        voice: bool,
        trigger_id: str | None = None,
        images: list[StoredImage] | None = None,
        workflow: str | None = None,
        documents: list[Artifact] | None = None,
        steerable: bool = False,
    ) -> TurnEnd:
        # Re-read under the lock: the previous turn may have stored a new session id.
        conversation = self._resolver.get(conversation_id)
        if conversation is None:
            log.info("conversation %s is gone; its queued turn is dropped", conversation_id)
            return TurnEnd(error="the conversation was deleted before its turn")

        steps: list[str] = []

        async def on_progress(event: ProgressEvent) -> None:
            if not steps or steps[-1] != event.label:
                steps.append(event.label)
            await self._delivery.report(conversation, event)
            self._notify(conversation_id, "progress", text=event.label)

        async def on_text(delta: TextDelta) -> None:
            self._notify(conversation_id, "delta", text=delta.text, restart=delta.restart)

        failure: Exception | None = None
        steerable = steerable and self._steering is not None
        if steerable:
            self._steering.open(conversation_id, user.id)  # type: ignore[union-attr]
        try:
            result = await self._engine.run_turn(
                TurnRequest(
                    conversation=conversation,
                    user=user,
                    binding=binding,
                    text=text,
                    voice=voice,
                    images=list(images or []),
                    documents=list(documents or []),
                    trigger_id=trigger_id,
                    workflow=workflow,
                    steerable=steerable,
                ),
                on_progress,
                on_text if self._observers else None,
            )
        except TurnRefusedError as exc:
            log.info("turn refused in conversation %s: %s", conversation_id, exc.reply)
            failure = exc
        except Exception as exc:
            log.exception("turn failed in conversation %s", conversation_id)
            failure = exc
        finally:
            if steerable:
                self._steering.close(conversation_id)  # type: ignore[union-attr]
            await self._delivery.finish(conversation)
            self._notify(conversation_id, "done")
            if steps:  # before the reply, where it happened
                await self._recorder.record(
                    conversation_id, MessageRole.ACTIVITY, "\n".join(steps), binding.channel
                )
        if failure is not None:
            text = (
                failure.reply
                if isinstance(failure, TurnRefusedError)
                else f"Something went wrong: {failure}"
            )
            await self._reply(conversation_id, text, binding.channel)
            return TurnEnd(error=str(failure) or type(failure).__name__)
        await self._remember_session(conversation, result.session_id, result.host)
        await self._reply(conversation_id, result.text, binding.channel)
        return TurnEnd(result=result)

    def _notify(self, conversation_id: str, kind: str, **fields: object) -> None:
        event = ConversationEvent(conversation_id=conversation_id, kind=kind, **fields)  # type: ignore[arg-type]
        for observer in self._observers:
            observer.notify(event)

    async def _remember_session(
        self, conversation: Conversation, session_id: str | None, host: str | None = None
    ) -> None:
        changes: dict[str, str | None] = {}
        if session_id and session_id != conversation.agent_session_id:
            changes["agent_session_id"] = session_id
        if host != conversation.last_host:
            changes["last_host"] = host
        if changes:
            await self._resolver.update(conversation.id, **changes)

    async def _reply(self, conversation_id: str, text: str, channel: str) -> None:
        """`channel` is where the turn was asked from; the reply goes everywhere."""
        conversation = self._resolver.get(conversation_id)
        if conversation is not None:
            await self._delivery.send(conversation, text)
        await self._recorder.record(conversation_id, MessageRole.ASSISTANT, text, channel)

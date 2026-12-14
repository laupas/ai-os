from collections.abc import Callable

from aios.config.icons_config import IconsConfig
from aios.conversations.conversation_delivery import ConversationDelivery
from aios.conversations.conversation_resolver import ConversationResolver
from aios.conversations.message_recorder import MessageRecorder
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.message_role import MessageRole
from aios.workflows.run_places import WEB, RunPlaces
from aios.workflows.run_session import RunSession
from aios.workflows.step_failed_error import StepFailedError


class RunConversation:
    """A run's own conversation, made when the run starts: what its steps send
    and post is recorded there, questions are asked there, and a failure is told
    there. It lives in the web console until it has to reach the user; then it is
    opened on their chat channels too (`RunPlaces`)."""

    def __init__(
        self,
        places: RunPlaces,
        resolver: ConversationResolver,
        recorder: MessageRecorder,
        delivery: ConversationDelivery,
        icons: Callable[[], IconsConfig] = IconsConfig,
    ) -> None:
        self._places = places
        self._resolver = resolver
        self._recorder = recorder
        self._delivery = delivery
        self._icons = icons

    def title(self, session: RunSession) -> str:
        return self._icons().mark("workflow") + session.run.workflow

    async def open(self, session: RunSession) -> tuple[str, ChannelBinding]:
        """The conversation's id and the binding it was opened with."""
        run = session.run
        if run.conversation_id is not None and run.binding is not None:
            return run.conversation_id, run.binding
        binding = await self._places.quiet(session.user, self.title(session))
        reached = False
        if binding is None:
            found = await self._places.reach(session.user, self.title(session))
            if not found:
                raise StepFailedError(f"{session.user.name} cannot be reached on any channel")
            binding, reached = found[0], True
            others = found[1:]
        else:
            others = []
        conversation = await self._resolver.resolve(binding, session.user)
        for other in others:
            conversation = await self._resolver.attach(conversation, other)
        await self._resolver.update(conversation.id, title=f"⚙️ {run.workflow}")
        await session.save(conversation_id=conversation.id, binding=binding, reached=reached)
        return conversation.id, binding

    async def reach(self, session: RunSession) -> tuple[str, ChannelBinding]:
        """Opens the conversation on the user's chat channels too, once; answers
        the binding to ask on (a chat channel's, where there is one)."""
        conversation_id, binding = await self.open(session)
        conversation = self._resolver.get(conversation_id)
        if conversation is None:
            raise StepFailedError("the run's conversation is gone")
        if not session.run.reached:
            for other in await self._places.reach(session.user, self.title(session), skip=[WEB]):
                conversation = await self._resolver.attach(conversation, other)
            await session.save(reached=True)
        chat = next((b for b in conversation.bindings if b.channel != WEB), None)
        return conversation_id, chat or binding

    async def tell(self, session: RunSession, text: str) -> None:
        """Says `text` in the conversation, wherever it reaches the user."""
        conversation_id, binding = await self.reach(session)
        conversation = self._resolver.get(conversation_id)
        if conversation is not None:
            await self._delivery.send(conversation, text)
        await self._recorder.record(conversation_id, MessageRole.ASSISTANT, text, binding.channel)

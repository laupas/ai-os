from aios.conversations.conversation_resolver import ConversationResolver
from aios.conversations.message_recorder import MessageRecorder
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.conversations.message_role import MessageRole
from aios.entities.conversations.opening_message import OpeningMessage
from aios.entities.users.user import User


class ConversationOpener:
    """Makes a message sent to someone on a chat channel the start of a conversation
    of theirs, so that when they reply the agent knows what they are answering
    (`OpeningPromptSection`). Only the recipient takes part: the reply is theirs."""

    def __init__(self, resolver: ConversationResolver, recorder: MessageRecorder) -> None:
        self._resolver = resolver
        self._recorder = recorder

    async def open(
        self, binding: ChannelBinding, recipient: User, opening: OpeningMessage
    ) -> Conversation:
        conversation = await self._resolver.resolve(binding, recipient)
        conversation = await self._resolver.save(
            conversation.model_copy(update={"opened_with": opening})
        )
        await self._recorder.record(
            conversation.id, MessageRole.ASSISTANT, opening.text, binding.channel
        )
        return conversation

from aios.conversations.artifact_store import ArtifactStore
from aios.conversations.image_store import ImageStore
from aios.conversations.message_recorder import MessageRecorder
from aios.conversations.turn_canceller import TurnCanceller
from aios.entities.conversations.conversation import Conversation
from aios.storage.collection import Collection


class ConversationDeleter:
    """Deletes a conversation, its message history, its artifacts and images, stopping
    its turn first.

    The agent's own session transcript (under CLAUDE_CONFIG_DIR) is left alone: it
    is the SDK's file, and nothing reaches it once the conversation is gone. A later
    message in the same Slack thread starts a new conversation.
    """

    def __init__(
        self,
        conversations: Collection[Conversation],
        recorder: MessageRecorder,
        canceller: TurnCanceller,
        artifacts: ArtifactStore | None = None,
        images: ImageStore | None = None,
    ) -> None:
        self._conversations = conversations
        self._recorder = recorder
        self._canceller = canceller
        self._artifacts = artifacts
        self._images = images

    async def delete(self, conversation_id: str) -> None:
        self._canceller.cancel(conversation_id)
        for message in await self._recorder.history(conversation_id):
            if self._artifacts is not None and message.artifact is not None:
                await self._artifacts.delete(message.artifact.id)
            if self._images is not None:
                for image in message.images:
                    await self._images.delete(image.id)
        await self._recorder.forget(conversation_id)
        await self._conversations.delete(conversation_id)

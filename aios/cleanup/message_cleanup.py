from datetime import datetime

from aios.cleanup.cleanup_part import CleanupPart
from aios.conversations.artifact_store import ArtifactStore
from aios.conversations.image_store import ImageStore
from aios.conversations.message_recorder import MessageRecorder
from aios.entities.conversations.conversation import Conversation
from aios.storage.collection import Collection


class MessageCleanup(CleanupPart):
    """Deletes single messages written before `before`, with the artifacts and images
    they carry, from every conversation. The conversation stays, and so does the agent's
    session: it still knows what was said."""

    key = "messages"

    def __init__(
        self,
        conversations: Collection[Conversation],
        recorder: MessageRecorder,
        artifacts: ArtifactStore,
        images: ImageStore,
    ) -> None:
        self._conversations = conversations
        self._recorder = recorder
        self._artifacts = artifacts
        self._images = images

    async def clean(self, before: datetime) -> int:
        count = 0
        for conversation in self._conversations.filter(lambda c: c.created_at < before):
            for message in await self._recorder.prune(conversation.id, before):
                if message.artifact is not None:
                    await self._artifacts.delete(message.artifact.id)
                for image in message.images:
                    await self._images.delete(image.id)
                count += 1
        return count

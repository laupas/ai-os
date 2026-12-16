import re

from aios.conversations.artifact_store import ArtifactStore
from aios.entities.artifacts.artifact import Artifact
from aios.entities.conversations.conversation import Conversation
from aios.entities.users.user import User
from aios.storage.collection import Collection

REFERENCE = re.compile(r"^(?:aios:artifact/)?([0-9a-f]{16})$")


class ReadableArtifacts:
    """An artifact named to be kept in a storage (`aios:artifact/<id>`, or its id), if
    it is in a conversation `user` may read: neither a person nor an agent working
    for one copies out what they could not open themselves."""

    def __init__(self, artifacts: ArtifactStore, conversations: Collection[Conversation]) -> None:
        self._artifacts = artifacts
        self._conversations = conversations

    async def get(self, reference: str, user: User, administrator: bool = False) -> Artifact | None:
        match = REFERENCE.match(reference.strip())
        artifact = await self._artifacts.get(match.group(1)) if match else None
        if artifact is None:
            return None
        if administrator:
            return artifact
        conversation = self._conversations.get(artifact.conversation_id)
        return artifact if conversation is not None and conversation.readable_by(user) else None

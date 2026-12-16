from aios.entities.conversations.conversation import Conversation
from aios.entities.users.user import User
from aios.storages.storage_access import StorageAccess
from aios.storages.storage_guidance import StorageGuidance


class StoragePromptSection:
    """Tells the main agent which storages it reaches in this conversation, and how
    far (`StorageGuidance`)."""

    def __init__(self, access: StorageAccess | None) -> None:
        self._access = access

    def lines(self, agent: str, user: User, conversation: Conversation) -> list[str]:
        if self._access is None:
            return []
        return StorageGuidance.lines(self._access.for_agent(agent, user, conversation.id))

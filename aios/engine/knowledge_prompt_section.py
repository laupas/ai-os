from aios.entities.conversations.conversation import Conversation
from aios.entities.users.user import User
from aios.knowledge.knowledge_access import KnowledgeAccess
from aios.knowledge.knowledge_guidance import KnowledgeGuidance


class KnowledgePromptSection:
    """Tells the main agent which knowledge collections it may search in this
    conversation and how to cite them (`KnowledgeGuidance`). In an embedded chat
    bound to collections it is told to answer from those only."""

    def __init__(self, access: KnowledgeAccess | None) -> None:
        self._access = access

    def lines(self, agent: str, user: User, conversation: Conversation) -> list[str]:
        if self._access is None:
            return []
        collections = self._access.for_agent(agent, user, conversation.id)
        only_these = self._access.bound(conversation.id) is not None
        return KnowledgeGuidance.lines(collections, only_these=only_these)

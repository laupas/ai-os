from aios.entities.conversations.conversation import Conversation
from aios.entities.users.user import User
from aios.spaces.space_access import SpaceAccess
from aios.spaces.space_guidance import SpaceGuidance


class SpacePromptSection:
    """Tells the main agent which spaces it reaches in this conversation, and how
    far (`SpaceGuidance`)."""

    def __init__(self, access: SpaceAccess | None) -> None:
        self._access = access

    def lines(self, agent: str, user: User, conversation: Conversation) -> list[str]:
        if self._access is None:
            return []
        return SpaceGuidance.lines(self._access.for_agent(agent, user, conversation.id))

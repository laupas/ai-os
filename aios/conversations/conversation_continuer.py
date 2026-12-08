from abc import ABC, abstractmethod


class ConversationContinuer(ABC):
    """Goes on with a conversation that is waiting for something done outside of it,
    e.g. a connector sign-in it asked for."""

    @abstractmethod
    async def continue_conversation(self, conversation_id: str, user_id: str, text: str) -> bool:
        """Runs `text` as a turn of `user_id` in the conversation, where it lives.
        Nothing happens (False) unless the user may chat and takes part in it.
        `text` is not shown as if the user had written it."""

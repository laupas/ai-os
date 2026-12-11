import asyncio
from typing import Any

from aios.common.clock import Clock
from aios.common.id_generator import IdGenerator
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.conversations.conversation_context import ConversationContext
from aios.entities.users.user import User
from aios.storage.collection import Collection

PLACES = "places"


class ConversationResolver:
    """Finds the conversation a channel binding belongs to, creating it if new.

    Every change goes through one lock and starts from the conversation as stored
    now: two first messages at once make one conversation, not two, and a change
    from a long turn (its session id) does not undo one made meanwhile (a share, a
    new place, a new participant)."""

    def __init__(
        self, conversations: Collection[Conversation], clock: Clock, ids: IdGenerator
    ) -> None:
        self._conversations = conversations
        self._clock = clock
        self._ids = ids
        self._lock = asyncio.Lock()

    def get(self, conversation_id: str) -> Conversation | None:
        return self._conversations.get(conversation_id)

    async def attach(self, conversation: Conversation, binding: ChannelBinding) -> Conversation:
        """Adds another place the conversation lives, e.g. the web console."""
        async with self._lock:
            current = self._conversations.get(conversation.id) or conversation
            if current.is_bound_to(binding):
                return current
            return await self._conversations.put(
                current.model_copy(update={"bindings": [*current.bindings, binding]})
            )

    def find(self, binding: ChannelBinding) -> Conversation | None:
        if not self._conversations.has_index(PLACES):
            self._conversations.index(PLACES, lambda c: [b.place_key() for b in c.bindings])
        found = self._conversations.lookup(PLACES, binding.place_key())
        return found[0] if found else None

    async def resolve(
        self,
        binding: ChannelBinding,
        user: User,
        agent: str | None = None,
        context: ConversationContext | None = None,
    ) -> Conversation:
        """`agent` and `context` are used only when the conversation is new."""
        async with self._lock:
            return await self._resolve(binding, user, agent, context)

    async def _resolve(
        self,
        binding: ChannelBinding,
        user: User,
        agent: str | None,
        context: ConversationContext | None,
    ) -> Conversation:
        conversation = self.find(binding)
        if conversation is None:
            now = self._clock.now()
            conversation = await self._conversations.put(
                Conversation(
                    id=self._ids.new_id(),
                    participants=[user.id],
                    bindings=[binding],
                    agent=agent,
                    context=context,
                    created_at=now,
                    updated_at=now,
                )
            )
        elif user.id not in conversation.participants:
            conversation = await self._conversations.put(
                conversation.model_copy(
                    update={"participants": [*conversation.participants, user.id]}
                )
            )
        return conversation

    async def save(self, conversation: Conversation) -> Conversation:
        return await self._conversations.put(
            conversation.model_copy(update={"updated_at": self._clock.now()})
        )

    async def update(self, conversation_id: str, **changes: Any) -> Conversation | None:
        """Sets `changes` on the conversation as stored now; None if it is gone."""
        async with self._lock:
            current = self._conversations.get(conversation_id)
            if current is None:
                return None
            return await self._conversations.put(
                current.model_copy(update={**changes, "updated_at": self._clock.now()})
            )

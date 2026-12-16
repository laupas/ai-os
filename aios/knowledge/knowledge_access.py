from aios.entities.conversations.conversation import Conversation
from aios.entities.embeds.embed import Embed
from aios.entities.knowledge.knowledge_collection import KnowledgeCollection
from aios.entities.storages.storage import Storage
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.users.audience import Audience

EMBED_CHANNEL = "embed"
"""`EmbedChannel.name`: a conversation bound there came from an embedded chat."""


class KnowledgeAccess:
    """Who may search which collection, in one place: the search tool, its approval
    rule, the subagents' tools, the prompt and the embed checks all ask here.

    A collection is searched only while it is switched on, by an agent it names in
    `agents`, for a user in its `available_to` (none: administrators only); in a
    conversation from an embedded chat bound to collections, only those."""

    def __init__(
        self,
        collections: Collection[KnowledgeCollection],
        embeds: Collection[Embed],
        conversations: Collection[Conversation],
        audience: Audience,
        storages: Collection[Storage] | None = None,
    ) -> None:
        self._storages = storages
        self._collections = collections
        self._embeds = embeds
        self._conversations = conversations
        self._audience = audience

    def all(self) -> list[KnowledgeCollection]:
        return sorted(self._collections.all(), key=lambda c: c.id)

    def usable_by(self, user: User) -> list[KnowledgeCollection]:
        return sorted(
            (
                c
                for c in self._collections.all()
                if c.enabled
                and self._audience.includes(user, c.available_to)
                and self._storages_readable(c, user)
            ),
            key=lambda c: c.id,
        )

    def for_agent(
        self, agent: str, user: User, conversation_id: str | None = None
    ) -> list[KnowledgeCollection]:
        """What `agent` may search in this conversation for `user`."""
        bound = self.bound(conversation_id)
        return [
            c
            for c in self.usable_by(user)
            if agent in c.agents and (bound is None or c.id in bound)
        ]

    def bound(self, conversation_id: str | None) -> list[str] | None:
        """The collections the conversation's embedded chat answers from; None when
        it came from no embedded chat, or from one bound to none."""
        embed = self.embed_of(conversation_id)
        return list(embed.knowledge) if embed is not None and embed.knowledge else None

    def embed_of(self, conversation_id: str | None) -> Embed | None:
        conversation = self._conversations.get(conversation_id) if conversation_id else None
        if conversation is None:
            return None
        binding = next((b for b in conversation.bindings if b.channel == EMBED_CHANNEL), None)
        return self._embeds.get(binding.address) if binding is not None else None

    def refusal(
        self, name: str, agent: str | None, user: User, conversation_id: str | None
    ) -> str | None:
        """Why `agent` may not search `name` for `user` here, or None."""
        collection = self._collections.get(name)
        if collection is None or not collection.enabled:
            return f"No knowledge collection called {name!r} is on."
        if agent is None or agent not in collection.agents:
            return f"{agent or 'This agent'} may not search the knowledge collection {name}."
        if not self._audience.includes(user, collection.available_to) or not (
            self._storages_readable(collection, user)
        ):
            return f"The knowledge collection {name} is not available to {user.name}."
        bound = self.bound(conversation_id)
        if bound is not None and name not in bound:
            return f"This embedded chat answers only from {', '.join(bound)}."
        return None

    def embed_problem(self, embed: Embed, user: User | None) -> str | None:
        """Why `embed` may not answer from its collections, or None. `user` is who
        uses it: the guest user of an anonymous one, the one asking otherwise;
        None checks only what does not depend on a user."""
        for name in embed.knowledge:
            collection = self._collections.get(name)
            if collection is None:
                return f"there is no knowledge collection called {name}"
            if not collection.enabled:
                return f"the knowledge collection {name} is switched off"
            if embed.agent not in collection.agents:
                return f"the knowledge collection {name} is not granted to the agent {embed.agent}"
            if user is not None and not (
                self._audience.includes(user, collection.available_to)
                and self._storages_readable(collection, user)
            ):
                return f"the knowledge collection {name} is not available to {user.name}"
        return None

    def _storages_readable(self, collection: KnowledgeCollection, user: User | None) -> bool:
        if self._storages is None:
            return True
        for name in collection.storages():
            storage = self._storages.get(name)
            if storage is None or not self._audience.includes(user, storage.available_to):
                return False
        return True

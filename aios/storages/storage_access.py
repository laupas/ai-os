from aios.entities.agents.data_access import DataAccess
from aios.entities.conversations.conversation import Conversation
from aios.entities.storages.storage import Storage
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.users.audience import Audience

EMBED_CHANNEL = "embed"
"""`EmbedChannel.name`: a conversation bound there came from an embedded chat."""


class StorageAccess:
    """Who may do what in which storage, in one place: the file tools, their approval
    rule, the subagents' tools, the routes and the console ask here.

    A person reads a storage when its `available_to` includes them, and changes it
    when its `writers` do too (none: administrators only). An agent reaches a storage
    as far as the storage's `agents` grants it, never further than the user it works
    for: a grant to write counts as one to read for a user who may not write, and
    as none for one who may not read. In an embedded chat no storage is reached. A
    storage that mirrors a folder (`sync`) is read-only for everyone: only its sync
    changes it."""

    def __init__(
        self,
        storages: Collection[Storage],
        conversations: Collection[Conversation],
        audience: Audience,
    ) -> None:
        self._storages = storages
        self._conversations = conversations
        self._audience = audience

    def all(self) -> list[Storage]:
        return sorted(self._storages.all(), key=lambda s: s.id)

    def get(self, name: str) -> Storage | None:
        return self._storages.get(name) if Storage.NAME.match(name or "") else None

    def readable_by(self, user: User | None) -> list[Storage]:
        return [s for s in self.all() if self.can_read(s, user)]

    def can_read(self, storage: Storage, user: User | None) -> bool:
        return self._audience.includes(user, storage.available_to)

    def can_write(self, storage: Storage, user: User | None) -> bool:
        return (
            storage.sync is None
            and self.can_read(storage, user)
            and self._audience.includes(user, storage.writers)
        )

    def agent_access(
        self, storage: Storage, agent: str | None, user: User, conversation_id: str | None = None
    ) -> DataAccess:
        granted = storage.agents.get(agent or "", DataAccess.NONE)
        if self.from_embed(conversation_id) or not self.can_read(storage, user):
            return DataAccess.NONE
        if granted.allows_write() and not self.can_write(storage, user):
            return DataAccess.READ
        return granted

    def for_agent(
        self, agent: str | None, user: User, conversation_id: str | None = None
    ) -> list[tuple[Storage, DataAccess]]:
        """The storages `agent` reaches for `user` here, with how far."""
        reached = [(s, self.agent_access(s, agent, user, conversation_id)) for s in self.all()]
        return [(s, a) for s, a in reached if a.allows_read()]

    def refusal(
        self,
        name: str,
        agent: str | None,
        user: User,
        conversation_id: str | None,
        write: bool = False,
    ) -> str | None:
        """Why `agent` may not read (or write) `name` for `user` here, or None."""
        storage = self.get(name)
        if storage is None:
            return f"There is no storage called {name!r}."
        if self.from_embed(conversation_id):
            return "Storages are not used in an embedded chat."
        if not self.can_read(storage, user):
            return f"The storage {name} is not available to {user.name}."
        access = self.agent_access(storage, agent, user, conversation_id)
        if not access.allows_read():
            return f"{agent or 'This agent'} may not use the storage {name}."
        if write and not access.allows_write():
            if storage.sync is not None:
                return (
                    f"The storage {name} mirrors a folder ({storage.sync.connector}): "
                    "change the files there, not here."
                )
            if storage.agents.get(agent or "", DataAccess.NONE).allows_write():
                return (
                    f"{user.name} may not change the storage {name}, "
                    "so neither may an agent working for them."
                )
            return f"{agent or 'This agent'} may only read the storage {name}."
        return None

    def from_embed(self, conversation_id: str | None) -> bool:
        conversation = self._conversations.get(conversation_id) if conversation_id else None
        return conversation is not None and any(
            b.channel == EMBED_CHANNEL for b in conversation.bindings
        )

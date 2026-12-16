from aios.entities.agents.data_access import DataAccess
from aios.entities.conversations.conversation import Conversation
from aios.entities.spaces.space import Space
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.users.audience import Audience

EMBED_CHANNEL = "embed"
"""`EmbedChannel.name`: a conversation bound there came from an embedded chat."""


class SpaceAccess:
    """Who may do what in which space, in one place: the file tools, their approval
    rule, the subagents' tools, the routes and the console ask here.

    A person reads a space when its `available_to` includes them, and changes it
    when its `writers` do too (none: administrators only). An agent reaches a space
    as far as the space's `agents` grants it, never further than the user it works
    for: a grant to write counts as one to read for a user who may not write, and
    as none for one who may not read. In an embedded chat no space is reached. A
    space that mirrors a folder (`sync`) is read-only for everyone: only its sync
    changes it."""

    def __init__(
        self,
        spaces: Collection[Space],
        conversations: Collection[Conversation],
        audience: Audience,
    ) -> None:
        self._spaces = spaces
        self._conversations = conversations
        self._audience = audience

    def all(self) -> list[Space]:
        return sorted(self._spaces.all(), key=lambda s: s.id)

    def get(self, name: str) -> Space | None:
        return self._spaces.get(name) if Space.NAME.match(name or "") else None

    def readable_by(self, user: User | None) -> list[Space]:
        return [s for s in self.all() if self.can_read(s, user)]

    def can_read(self, space: Space, user: User | None) -> bool:
        return self._audience.includes(user, space.available_to)

    def can_write(self, space: Space, user: User | None) -> bool:
        return (
            space.sync is None
            and self.can_read(space, user)
            and self._audience.includes(user, space.writers)
        )

    def agent_access(
        self, space: Space, agent: str | None, user: User, conversation_id: str | None = None
    ) -> DataAccess:
        granted = space.agents.get(agent or "", DataAccess.NONE)
        if self.from_embed(conversation_id) or not self.can_read(space, user):
            return DataAccess.NONE
        if granted.allows_write() and not self.can_write(space, user):
            return DataAccess.READ
        return granted

    def for_agent(
        self, agent: str | None, user: User, conversation_id: str | None = None
    ) -> list[tuple[Space, DataAccess]]:
        """The spaces `agent` reaches for `user` here, with how far."""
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
        space = self.get(name)
        if space is None:
            return f"There is no space called {name!r}."
        if self.from_embed(conversation_id):
            return "Spaces are not used in an embedded chat."
        if not self.can_read(space, user):
            return f"The space {name} is not available to {user.name}."
        access = self.agent_access(space, agent, user, conversation_id)
        if not access.allows_read():
            return f"{agent or 'This agent'} may not use the space {name}."
        if write and not access.allows_write():
            if space.sync is not None:
                return (
                    f"The space {name} mirrors a folder ({space.sync.connector}): "
                    "change the files there, not here."
                )
            if space.agents.get(agent or "", DataAccess.NONE).allows_write():
                return (
                    f"{user.name} may not change the space {name}, "
                    "so neither may an agent working for them."
                )
            return f"{agent or 'This agent'} may only read the space {name}."
        return None

    def from_embed(self, conversation_id: str | None) -> bool:
        conversation = self._conversations.get(conversation_id) if conversation_id else None
        return conversation is not None and any(
            b.channel == EMBED_CHANNEL for b in conversation.bindings
        )

from aios.agents.agent_catalog import AgentCatalog
from aios.agents.agent_unavailable_error import AgentUnavailableError
from aios.entities.embeds.embed import Embed
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.knowledge.knowledge_access import KnowledgeAccess
from aios.storage.collection import Collection
from aios.users.audience import Audience
from aios.users.authorizer import Authorizer

GUEST_RIGHTS = frozenset({Permission.CHAT, Permission.VOICE})


class EmbedAccess:
    """Which embedded chats there are, and who may use one: a user with the chat
    permission who is in the embed's `available_to` and in its agent's. Asked when a
    browser is connected and again on every request, so a change to either list, or
    an embed switched off, applies at once. An anonymous embed's visitors are its
    `guest_user`, who must stay a user with no right but chatting. The knowledge
    collections it answers from must be granted to its agent and available to the
    user (`KnowledgeAccess.embed_problem`)."""

    def __init__(
        self,
        embeds: Collection[Embed],
        agents: AgentCatalog,
        audience: Audience,
        authorizer: Authorizer,
        users: Collection[User],
        knowledge: KnowledgeAccess | None = None,
    ) -> None:
        self._knowledge = knowledge
        self._users = users
        self._embeds = embeds
        self._agents = agents
        self._audience = audience
        self._authorizer = authorizer

    def find(self, embed_id: str) -> Embed | None:
        """The embed of that name while it is switched on."""
        embed = self._embeds.get(embed_id)
        return embed if embed is not None and embed.enabled else None

    def guest_user(self, embed: Embed) -> User | None:
        """The user named as `embed`'s guest, whether or not it may be one."""
        return self._users.get(embed.guest_user) if embed.guest_user else None

    def guest(self, embed: Embed) -> User | None:
        """The user an anonymous embed's visitors chat as, while it may be one."""
        if not embed.anonymous or embed.guest_user is None:
            return None
        user = self._users.get(embed.guest_user)
        if user is None or self.guest_problem(user, embed) is not None:
            return None
        return user

    def guest_problem(self, user: User, embed: Embed) -> str | None:
        """Why `user` cannot be `embed`'s guest, or None. Anyone on the internet
        chats as this user, so it may hold no right but chatting (and voice)."""
        extra = self._authorizer.permissions_of(user) - GUEST_RIGHTS
        if extra:
            return (
                f"the guest user {user.name} may only chat; it also has: {', '.join(sorted(extra))}"
            )
        return self.refusal(user, embed, as_guest=True)

    def refusal(self, user: User, embed: Embed, as_guest: bool = False) -> str | None:
        """Why `user` may not use `embed`, or None when they may. `as_guest` words it
        for the one saving an anonymous embed, where `user` is its guest user rather
        than the reader: administrators are not it, so the message says what to pick."""
        whom = f"the guest user {user.name}" if as_guest else "you"
        if not self._authorizer.has(user, Permission.CHAT):
            return f"{whom} may not chat with ai-os"
        if not self._audience.includes(user, embed.available_to):
            if as_guest:
                return (
                    f'the guest user {user.name} must be in "Who may use it": '
                    "administrators only is not enough. Choose Everyone or a group it is in"
                )
            return f"{embed.title} is not available to you"
        try:
            agent = self._agents.main(embed.agent)
        except AgentUnavailableError as exc:
            return str(exc)
        if not self._audience.includes(user, agent.available_to):
            return f"the agent {embed.agent} is not available to {whom}"
        if self._knowledge is not None:
            return self._knowledge.embed_problem(embed, user)
        return None

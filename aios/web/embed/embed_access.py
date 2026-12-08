from aios.agents.agent_catalog import AgentCatalog
from aios.agents.agent_unavailable_error import AgentUnavailableError
from aios.entities.embeds.embed import Embed
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.users.audience import Audience
from aios.users.authorizer import Authorizer


class EmbedAccess:
    """Which embedded chats there are, and who may use one: a user with the chat
    permission who is in the embed's `available_to` and in its agent's. Asked when a
    browser is connected and again on every request, so a change to either list, or
    an embed switched off, applies at once."""

    def __init__(
        self,
        embeds: Collection[Embed],
        agents: AgentCatalog,
        audience: Audience,
        authorizer: Authorizer,
    ) -> None:
        self._embeds = embeds
        self._agents = agents
        self._audience = audience
        self._authorizer = authorizer

    def find(self, embed_id: str) -> Embed | None:
        """The embed of that name while it is switched on."""
        embed = self._embeds.get(embed_id)
        return embed if embed is not None and embed.enabled else None

    def refusal(self, user: User, embed: Embed) -> str | None:
        """Why `user` may not use `embed`, or None when they may."""
        if not self._authorizer.has(user, Permission.CHAT):
            return "you may not chat with ai-os"
        if not self._audience.includes(user, embed.available_to):
            return f"{embed.title} is not available to you"
        try:
            agent = self._agents.main(embed.agent)
        except AgentUnavailableError as exc:
            return str(exc)
        if not self._audience.includes(user, agent.available_to):
            return f"the agent {embed.agent} is not available to you"
        return None

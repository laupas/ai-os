from pathlib import Path

from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.embeds.embed import Embed
from aios.entities.users.user import User
from aios.tools.knowledge_access_approval_rule import KnowledgeAccessApprovalRule
from aios.tools.knowledge_search_tool import KnowledgeSearchTool
from aios.tools.tool_context import ToolContext
from aios.users.permission_audience import PermissionAudience
from tests.fakes.world import World
from tests.knowledge.knowledge_world import KnowledgeWorld


class KnowledgeToolWorld:
    """A `World` (Alice an administrator, Bob not) with knowledge, the search tool
    and its rule. Collections are made by each test."""

    def __init__(self, tmp_path: Path) -> None:
        self.world = World()
        w = self.world
        self.knowledge = KnowledgeWorld(
            tmp_path, w.store, w.conversations, PermissionAudience(w.authorizer), w.clock
        )
        self.tool = KnowledgeSearchTool(self.knowledge.access, self.knowledge.search)
        self.rule = KnowledgeAccessApprovalRule(self.knowledge.access)

    async def setup(self) -> "KnowledgeToolWorld":
        await self.world.setup()
        return self

    async def conversation(self, cid: str, channel: str = "web", address: str = "x") -> str:
        now = self.world.clock.now()
        binding = ChannelBinding(channel=channel, address=address, thread=cid)
        await self.world.conversations.put(
            Conversation(id=cid, bindings=[binding], created_at=now, updated_at=now)
        )
        return cid

    async def embed(self, name: str, agent: str, knowledge: list[str]) -> Embed:
        return await self.knowledge.embeds.put(
            Embed(
                id=name,
                title=name,
                agent=agent,
                allowed_origins=["https://intranet.example"],
                knowledge=knowledge,
                available_to=["everyone"],
            )
        )

    @staticmethod
    def context(user: User, conversation_id: str = "c1") -> ToolContext:
        return ToolContext(
            conversation_id=conversation_id,
            user=user,
            binding=ChannelBinding(channel="web", address=user.id, thread="t"),
        )

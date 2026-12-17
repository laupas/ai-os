from aios.conversations.conversation_resolver import ConversationResolver
from aios.conversations.message_recorder import MessageRecorder
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.message_role import MessageRole
from aios.web.web_caller import WebCaller

TITLE = "MCP"
VIA = "mcp"


class McpCallConversation:
    """Where a user's direct connector calls from an MCP client show: one web
    conversation of theirs, titled "MCP". Each call is recorded there, and a call
    that needs an approval asks there, so the console shows the question (and the
    Approvals page lists it) while the client waits."""

    def __init__(self, resolver: ConversationResolver, recorder: MessageRecorder) -> None:
        self._resolver = resolver
        self._recorder = recorder

    async def open(self, caller: WebCaller) -> tuple[str, ChannelBinding]:
        binding = ChannelBinding(
            channel=caller.account.channel,
            address=caller.account.address,
            thread=f"mcp-{caller.user.id}",
        )
        conversation = await self._resolver.resolve(binding, caller.user, None)
        if conversation.via != VIA:
            await self._resolver.update(conversation.id, via=VIA, title=TITLE)
        return conversation.id, binding

    async def note(self, conversation_id: str, caller: WebCaller, text: str) -> None:
        await self._recorder.record(
            conversation_id, MessageRole.TOOL, text, caller.account.channel, caller.user.id
        )

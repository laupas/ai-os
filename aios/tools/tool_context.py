from pydantic import BaseModel

from aios.approvals.host_scope import HostScope
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.user import User


class ToolContext(BaseModel):
    """The turn a tool call belongs to."""

    conversation_id: str
    user: User
    binding: ChannelBinding
    host: HostScope | None = None
    """Where the turn runs when on a runner; None in ai-os itself."""

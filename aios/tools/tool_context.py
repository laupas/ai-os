from pydantic import BaseModel, ConfigDict, Field

from aios.admission.turn_slot import TurnSlot
from aios.approvals.host_scope import HostScope
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.user import User


class ToolContext(BaseModel):
    """The turn a tool call belongs to."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    conversation_id: str
    user: User
    binding: ChannelBinding
    host: HostScope | None = None
    """Where the turn runs when on a runner; None in ai-os itself."""
    slot: TurnSlot | None = Field(default=None, exclude=True)
    """The turn's slot here, lent to another turn while this one only waits."""

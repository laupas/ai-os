from pydantic import BaseModel, ConfigDict, Field

from aios.admission.turn_slot import TurnSlot
from aios.approvals.host_scope import HostScope
from aios.engine.agent_engine import ProgressCallback
from aios.engine.turn_deadline import TurnDeadline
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
    deadline: TurnDeadline | None = Field(default=None, exclude=True)
    """The turn's time limit, held while a tool only waits for other work."""
    progress: ProgressCallback | None = Field(default=None, exclude=True)
    """Reports to the turn's progress, e.g. what a delegated agent is doing."""
    steerable: bool = False
    """Messages its user sends meanwhile go into the turn (`SteeringHook`); work it
    hands on (`run_remote_agent`) takes them too."""
    agent: str | None = None
    """The agent making this call, from its permit (`ToolPermit`); None when the
    call came without one."""

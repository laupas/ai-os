from datetime import datetime

from pydantic import BaseModel

from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation_context import ConversationContext
from aios.entities.conversations.conversation_status import ConversationStatus
from aios.entities.conversations.opening_message import OpeningMessage
from aios.entities.users.user import User


class Conversation(BaseModel):
    """A conversation, independent of the channel it started on."""

    id: str
    title: str | None = None
    participants: list[str] = []
    bindings: list[ChannelBinding] = []
    agent_session_id: str | None = None
    last_host: str | None = None
    """The runner its last turn ran on; None for ai-os itself. The next turn
    tries there first."""
    agent: str | None = None
    """The agent that answers here instead of the orchestrator. Set when the
    conversation starts and kept, since its session belongs to that agent."""
    context: ConversationContext | None = None
    """Where it was started, as that place told (an embedded chat); set when it
    starts and kept."""
    opened_with: OpeningMessage | None = None
    """The message sent on someone's behalf that started it, if it began so; set
    when it starts and kept."""
    started_from: str | None = None
    """The conversation whose agent started this one with `run_agent`; set when it
    starts and kept. Such a conversation may not start another agent, so agents
    cannot start each other in a loop."""
    via: str | None = None
    """The client it was started from when that is no channel of its own: `mcp`
    for an MCP client (`McpTools`), which talks through a web binding. Shown with
    the channels; set when it starts and kept."""
    hidden: bool = False
    """A quiet trigger run's conversation while its agent decides whether there is
    anything to report: listed and searched nowhere. Deleted when it stays quiet,
    shown when it reports."""
    trigger_id: str | None = None
    """The trigger whose run started it; set when it starts and kept (a rename of
    the trigger follows)."""
    goal_id: str | None = None
    """The goal it belongs to (`Goal`): set when an agent creates or updates a goal
    from it, when a goal's follow-up reports in it, or by a participant who attaches
    it. A goal's conversations are found by this alone."""
    team_ids: list[str] = []
    """Teams it is shared with: their members may read it and write in it, which
    makes them participants. Set by a participant, only to their own teams."""
    status: ConversationStatus = ConversationStatus.OPEN
    created_at: datetime
    updated_at: datetime

    def readable_by(self, user: User) -> bool:
        """Whether `user` takes part in it or is in a team it is shared with."""
        return user.id in self.participants or bool(set(self.team_ids) & set(user.team_ids))

    def is_bound_to(self, binding: ChannelBinding) -> bool:
        return any(b.same_place(binding) for b in self.bindings)

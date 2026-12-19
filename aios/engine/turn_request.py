from pydantic import BaseModel, ConfigDict, Field

from aios.admission.turn_slot import TurnSlot
from aios.entities.artifacts.artifact import Artifact
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.conversations.stored_image import StoredImage
from aios.entities.users.user import User


class TurnRequest(BaseModel):
    """One user message to answer, with who sent it and where."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    conversation: Conversation
    user: User
    binding: ChannelBinding
    text: str
    voice: bool = False
    """The reply will be read aloud, so it should be written for listening."""
    images: list[StoredImage] = []
    """Images sent with the message; the agent sees them with `text`."""
    documents: list[Artifact] = []
    """Documents sent with the message (PDFs, Office and text files) (`DocumentKeeper`); the agent
    reads them with `text`."""
    trigger_id: str | None = None
    """The trigger that started the turn, if one did."""
    workflow: str | None = None
    """The workflow the turn is a step of, if it is one."""
    steerable: bool = False
    """Messages its user sends while it runs go into it (`SteeringHook`): only a
    turn that answers a person's message, never a trigger's or a workflow step's."""
    own_history: bool = True
    """The conversation's recorded messages are this agent's own, so a turn that
    cannot resume its session may start from them. False for work handed to
    another agent in the same conversation (`run_remote_agent`)."""
    overflow_to: str | None = None
    """The runner that takes this turn as overflow, its place already reserved
    under `overflow_run`; None where it runs as its agent says."""
    overflow_run: str | None = None
    queued_seconds: float = 0.0
    """How long it waited for a slot before it started."""
    slot: TurnSlot | None = Field(default=None, exclude=True)
    """The slot it runs in here; None on a runner, or where nothing admits turns."""

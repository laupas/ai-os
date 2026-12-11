from pydantic import BaseModel

from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.conversations.stored_image import StoredImage
from aios.entities.users.user import User


class TurnRequest(BaseModel):
    """One user message to answer, with who sent it and where."""

    conversation: Conversation
    user: User
    binding: ChannelBinding
    text: str
    voice: bool = False
    """The reply will be read aloud, so it should be written for listening."""
    images: list[StoredImage] = []
    """Images sent with the message; the agent sees them with `text`."""
    trigger_id: str | None = None
    """The trigger that started the turn, if one did."""
    workflow: str | None = None
    """The workflow the turn is a step of, if it is one."""

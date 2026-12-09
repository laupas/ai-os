from pydantic import BaseModel

from aios.conversations.attachment import Attachment
from aios.conversations.inbound_image import InboundImage
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.channel_account import ChannelAccount


class InboundMessage(BaseModel):
    """A message a channel received, before anything has been decided about it."""

    binding: ChannelBinding
    sender: ChannelAccount
    text: str
    attachments: list[Attachment] = []
    images: list[InboundImage] = []
    """Images to show the agent, downloaded by the channel; `text` may then be empty."""
    voice: bool = False
    """Spoken rather than typed, and the reply will be read aloud. A spoken message
    never answers an approval: speech can be misheard, or come from someone else."""

from pydantic import BaseModel

from aios.conversations.attachment import Attachment
from aios.conversations.inbound_file import InboundFile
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
    files: list[InboundFile] = []
    """Documents to show the agent (PDFs, Office and text files), kept with the
    conversation as artifacts."""
    voice: bool = False
    """Spoken rather than typed, and the reply will be read aloud. A spoken message
    never answers an approval: speech can be misheard, or come from someone else."""
    agent: str | None = None
    """The agent that answers, when this message starts a new conversation (a mail
    route's); ignored for a conversation that exists."""
    answers_approvals: bool = True
    """Whether a reply such as "yes" may answer a pending approval. False for a
    channel whose sender is not proven well enough for that (mail, which answers
    approvals only through its own stricter check)."""
    steers: bool = True
    """Whether, sent while a turn of its sender runs, it goes into that turn
    (`SteeringInbox`). False for mail, whose reply waits for the next turn."""

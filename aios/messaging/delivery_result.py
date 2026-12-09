from pydantic import BaseModel

from aios.entities.conversations.channel_binding import ChannelBinding


class DeliveryResult(BaseModel):
    ok: bool
    detail: str = ""
    """Provider message id on success, the error on failure."""
    binding: ChannelBinding | None = None
    """Where a reply to it arrives, for a sender on a chat channel (Teams): the
    message then opens a conversation there."""

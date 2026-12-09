from pydantic import BaseModel


class OpeningMessage(BaseModel):
    """A message ai-os sent someone on another user's behalf (`send_message`), which
    opened the conversation their reply goes to."""

    text: str
    sender_id: str
    sender_name: str
    via: str

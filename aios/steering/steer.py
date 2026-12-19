from pydantic import BaseModel


class Steer(BaseModel):
    """A message its user sent to a conversation while a turn of theirs was running,
    waiting to be handed to that turn (`SteeringInbox`)."""

    id: str
    conversation_id: str
    user_id: str
    sender_name: str
    text: str
    notice: str
    """What progress shows once the agent has it ("Got it: …"), in the user's
    language."""

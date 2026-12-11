from pydantic import BaseModel


class TurnAnswer(BaseModel):
    """The reply of a turn asked for by code (`TurnAsker`)."""

    conversation_id: str
    text: str
    cost_usd: float = 0.0

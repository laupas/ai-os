from pydantic import BaseModel

from aios.engine.turn_result import TurnResult


class StartedTurn(BaseModel):
    """What a turn started without a chat message came to (`TurnStarter`)."""

    conversation_id: str
    result: TurnResult | None = None
    """None when it failed or was stopped."""
    error: str | None = None
    """Why it failed, when it did."""

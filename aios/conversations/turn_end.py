from pydantic import BaseModel

from aios.engine.turn_result import TurnResult


class TurnEnd(BaseModel):
    """How one turn in a conversation ended: its result, or why there is none."""

    result: TurnResult | None = None
    error: str | None = None
    """The failure, or None when it was stopped or never ran."""

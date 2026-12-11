from datetime import datetime

from pydantic import BaseModel

from aios.admission.turn_priority import TurnPriority


class AdmittedTurn(BaseModel):
    """A turn asking for a slot, running in one or waiting, as the load view shows it."""

    conversation_id: str
    user_id: str
    user_name: str
    agent: str
    priority: TurnPriority
    since: datetime
    """When it asked for its slot."""

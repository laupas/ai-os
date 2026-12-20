from typing import Literal

from pydantic import BaseModel, Field

from aios.entities.users.permission import Permission


class ActivationRequest(BaseModel):
    """Switching on powerful rights: which, for how long, and why."""

    permissions: set[Permission] = Field(min_length=1)
    hours: Literal[1, 4, 8]
    reason: str = Field(min_length=5, max_length=500)

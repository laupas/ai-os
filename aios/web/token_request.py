from typing import Literal

from pydantic import BaseModel, Field


class TokenRequest(BaseModel):
    """A new API token as the console asks for it."""

    name: str = Field(min_length=1, max_length=80)
    days: Literal[30, 90, 365] = 90
    read_only: bool = False

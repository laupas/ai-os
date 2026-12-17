from typing import Literal

from pydantic import BaseModel, Field


class TokenRequest(BaseModel):
    """A new token as the console asks for it: for the API, or for an MCP client
    (which is never read only: asking ai-os is a change). `user_id` makes it for
    someone else, which only an administrator may."""

    kind: Literal["api", "mcp"] = "api"
    name: str = Field(min_length=1, max_length=80)
    days: Literal[30, 90, 365] = 90
    read_only: bool = False
    user_id: str | None = Field(default=None, max_length=200)

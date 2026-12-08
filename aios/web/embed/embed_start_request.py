from typing import Any

from pydantic import BaseModel, Field


class EmbedStartRequest(BaseModel):
    """The first message of an embedded chat's conversation, with the values the
    page around it gave."""

    text: str = Field(min_length=1)
    page: dict[str, Any] = {}

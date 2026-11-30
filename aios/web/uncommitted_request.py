from typing import Literal

from pydantic import BaseModel


class UncommittedRequest(BaseModel):
    """Commit the uncommitted edits to the running branch, or discard them."""

    action: Literal["commit", "discard"]

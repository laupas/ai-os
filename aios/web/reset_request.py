from pydantic import BaseModel


class ResetRequest(BaseModel):
    """Point `branch` at `to`: another branch, or `origin/<branch>`."""

    branch: str
    to: str

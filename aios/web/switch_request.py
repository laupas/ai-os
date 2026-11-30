from typing import Literal

from pydantic import BaseModel


class SwitchRequest(BaseModel):
    branch: str
    edits: Literal["refuse", "commit", "discard", "carry"] = "refuse"
    """Uncommitted edits: refuse the switch, commit them to the branch left,
    discard them, or carry them over uncommitted."""

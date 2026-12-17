from typing import Any, Literal

from pydantic import BaseModel


class ApprovalChange(BaseModel):
    """The configuration change an approval decides, as the configurator asked for
    it: kept so that whoever answers can be checked against the change itself, not
    only against one fixed right (`ApproverCheck`)."""

    kind: str
    """`agents`, `skills` or `connectors`."""
    name: str
    action: Literal["save", "delete"]
    document: dict[str, Any] | None = None
    """The whole document a save writes; None for a delete."""

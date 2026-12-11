from typing import Any

from pydantic import BaseModel


class WorkflowSaveRequest(BaseModel):
    """A workflow from the console: as an object (the editor) or as YAML text (its
    YAML tab). Exactly one of them."""

    workflow: dict[str, Any] | None = None
    yaml: str | None = None

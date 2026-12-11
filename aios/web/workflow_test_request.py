from typing import Any

from pydantic import BaseModel, Field


class WorkflowTestRequest(BaseModel):
    """One step to test, in the workflow as it is being edited (saved or not)."""

    workflow: dict[str, Any]
    step: str = Field(min_length=1)

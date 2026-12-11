from typing import Any

from pydantic import BaseModel


class WorkflowRunRequest(BaseModel):
    inputs: dict[str, Any] = {}

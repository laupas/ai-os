from typing import Any

from pydantic import BaseModel


class WorkflowInputsRequest(BaseModel):
    inputs: dict[str, Any] = {}

from pydantic import BaseModel, ConfigDict


class ApprovalConfig(BaseModel):
    """How approvals are asked. Which tools ask is under `permissions`."""

    model_config = ConfigDict(use_attribute_docstrings=True)

    timeout_seconds: int = 86400
    """An unanswered approval is treated as No after this long. The turn waits for it:
    time spent waiting does not count against `agent.turn_timeout_seconds`."""
